import * as path from 'node:path';
import { CfnOutput, Duration, RemovalPolicy, Stack, TimeZone, type StackProps } from 'aws-cdk-lib';
import { CfnStage, CorsHttpMethod, HttpApi, HttpMethod } from 'aws-cdk-lib/aws-apigatewayv2';
import { HttpLambdaIntegration } from 'aws-cdk-lib/aws-apigatewayv2-integrations';
import * as cloudwatch from 'aws-cdk-lib/aws-cloudwatch';
import * as cwActions from 'aws-cdk-lib/aws-cloudwatch-actions';
import * as dynamodb from 'aws-cdk-lib/aws-dynamodb';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as logs from 'aws-cdk-lib/aws-logs';
import * as scheduler from 'aws-cdk-lib/aws-scheduler';
import * as targets from 'aws-cdk-lib/aws-scheduler-targets';
import * as sns from 'aws-cdk-lib/aws-sns';
import type { Construct } from 'constructs';

export interface ApiStackProps extends StackProps {
  allowedOrigins: string[];
}

const AI_APP_DIR = path.join(__dirname, '../../apps/ai');

// ชื่อ SSM parameter (SecureString) ที่เก็บ Gemini API key ผู้ใช้สร้างเองผ่าน Console
// CDK ไม่สร้างให้ เพราะ CloudFormation สร้าง SecureString ไม่ได้ และค่า key จะไปอยู่ใน template
const GEMINI_KEY_PARAM = '/trading-copilot/gemini-api-key';

export class ApiStack extends Stack {
  constructor(scope: Construct, id: string, props: ApiStackProps) {
    super(scope, id, props);

    // package โค้ด Python + ไลบรารีใน container Linux ของ Lambda (ต้องเปิด Docker แค่ตอน build)
    // ใช้ uv.lock เป็นตัวกำหนดเวอร์ชัน ไลบรารีจึงตรงกับที่รัน test ในเครื่อง
    const aiCode = lambda.Code.fromAsset(AI_APP_DIR, {
      exclude: ['.venv', 'tests', '**/__pycache__', '.pytest_cache', '.ruff_cache'],
      bundling: {
        image: lambda.Runtime.PYTHON_3_12.bundlingImage,
        environment: { UV_CACHE_DIR: '/tmp/uv-cache', PIP_NO_CACHE_DIR: '1' },
        command: [
          'bash',
          '-c',
          [
            'pip install -q --target /tmp/uv uv',
            'PYTHONPATH=/tmp/uv python -m uv export --frozen --no-dev --no-hashes --no-emit-project -o /tmp/requirements.txt',
            'pip install -q -r /tmp/requirements.txt -t /asset-output',
            // zip จำกัด 250 MB: ตัดชุด test ที่มากับ pandas/numpy ซึ่ง Lambda ไม่ได้ใช้
            'rm -rf /asset-output/pandas/tests /asset-output/numpy/*/tests /asset-output/numpy/tests',
            'cp -r src/copilot_ai /asset-output/',
          ].join(' && '),
        ],
      },
    });

    // ตารางเดียวเก็บข้อมูลหลายชนิด แยกด้วย pk/sk (ดู apps/ai/src/copilot_ai/repository.py)
    // คิดเงินตามการใช้งานจริง และไม่ลบตาราง/ข้อมูลแม้ลบ stack (ข้อมูลผู้ใช้หายไม่ได้)
    const table = new dynamodb.TableV2(this, 'Table', {
      tableName: 'TradingCopilot',
      partitionKey: { name: 'pk', type: dynamodb.AttributeType.STRING },
      sortKey: { name: 'sk', type: dynamodb.AttributeType.STRING },
      billing: dynamodb.Billing.onDemand(),
      deletionProtection: true,
      pointInTimeRecoverySpecification: { pointInTimeRecoveryEnabled: true },
      removalPolicy: RemovalPolicy.RETAIN,
      // ผลวิเคราะห์ตั้งเวลาหมดอายุไว้ใน expires_at DynamoDB ลบให้เองโดยไม่คิดเงิน
      timeToLiveAttribute: 'expires_at',
    });

    // ให้สิทธิ์เฉพาะคำสั่งที่โค้ดใช้จริง (แคบกว่า grantReadData ที่รวม Scan ฯลฯ)
    const allowTable = (fn: lambda.IFunction, actions: string[]) =>
      fn.addToRolePolicy(
        new iam.PolicyStatement({
          actions: actions.map((a) => `dynamodb:${a}`),
          resources: [table.tableArn],
        }),
      );

    const logGroup = (id: string) =>
      new logs.LogGroup(this, id, {
        retention: logs.RetentionDays.TWO_WEEKS,
        removalPolicy: RemovalPolicy.DESTROY,
      });

    const quotesFn = new lambda.Function(this, 'QuotesFn', {
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: 'copilot_ai.handlers.quotes.handler',
      code: aiCode,
      architecture: lambda.Architecture.X86_64,
      memorySize: 512,
      timeout: Duration.seconds(30),
      environment: { TABLE_NAME: table.tableName },
      logGroup: logGroup('QuotesFnLogs'),
    });
    // อ่านราคาจากตาราง ถ้ายังไม่มี (หุ้นที่เพิ่งเพิ่ม) ดึงจาก Yahoo แล้วเขียนเก็บ
    allowTable(quotesFn, ['Query', 'BatchWriteItem']);

    const analyzeFn = new lambda.Function(this, 'AnalyzeFn', {
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: 'copilot_ai.handlers.analyze.handler',
      code: aiCode,
      architecture: lambda.Architecture.X86_64,
      // memory มากขึ้น = CPU มากขึ้น โหลด pandas และคำนวณเร็วขึ้น
      memorySize: 1024,
      // ต้องจบก่อน API Gateway ตัดที่ 30 วินาที
      timeout: Duration.seconds(28),
      environment: {
        TABLE_NAME: table.tableName,
        GEMINI_API_KEY_PARAM: GEMINI_KEY_PARAM,
        LLM_MODELS: 'gemini/gemini-3.5-flash-lite,gemini/gemini-3.1-flash-lite',
      },
      logGroup: logGroup('AnalyzeFnLogs'),
    });
    // PutItem: เก็บผลวิเคราะห์ไว้ใช้ซ้ำทั้งวัน (ประหยัดโควตา AI)
    allowTable(analyzeFn, ['GetItem', 'Query', 'BatchWriteItem', 'PutItem']);

    const watchlistFn = new lambda.Function(this, 'WatchlistFn', {
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: 'copilot_ai.handlers.watchlist.handler',
      code: aiCode,
      architecture: lambda.Architecture.X86_64,
      memorySize: 512,
      // ตอนเพิ่มหุ้นต้องถาม Yahoo ก่อนว่ามีหุ้นนี้จริง
      timeout: Duration.seconds(20),
      environment: { TABLE_NAME: table.tableName },
      logGroup: logGroup('WatchlistFnLogs'),
    });
    allowTable(watchlistFn, ['Query', 'PutItem', 'DeleteItem']);

    const historyFn = new lambda.Function(this, 'HistoryFn', {
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: 'copilot_ai.handlers.history.handler',
      code: aiCode,
      architecture: lambda.Architecture.X86_64,
      memorySize: 1024,
      timeout: Duration.seconds(28),
      environment: { TABLE_NAME: table.tableName },
      logGroup: logGroup('HistoryFnLogs'),
    });
    allowTable(historyFn, ['GetItem', 'Query', 'BatchWriteItem']);

    // ค้นหุ้นจากชื่อย่อ/ชื่อบริษัทผ่าน Yahoo ไม่ต้องใช้ฐานข้อมูล จึงไม่ให้สิทธิ์ DynamoDB เลย
    const searchFn = new lambda.Function(this, 'SearchFn', {
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: 'copilot_ai.handlers.search.handler',
      code: aiCode,
      architecture: lambda.Architecture.X86_64,
      memorySize: 512,
      timeout: Duration.seconds(15),
      logGroup: logGroup('SearchFnLogs'),
    });

    // ดึงแท่งราคารายวันเก็บลงตาราง หน้าเว็บจะอ่านจากตารางแทนการเรียก Yahoo ทุกครั้ง
    const ingestFn = new lambda.Function(this, 'IngestFn', {
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: 'copilot_ai.handlers.ingest.handler',
      code: aiCode,
      architecture: lambda.Architecture.X86_64,
      memorySize: 1024,
      // หุ้นสูงสุด 20 ตัว ครั้งแรกดึงย้อนหลัง 2 ปีทุกตัว
      timeout: Duration.minutes(5),
      environment: { TABLE_NAME: table.tableName },
      logGroup: logGroup('IngestFnLogs'),
    });
    allowTable(ingestFn, ['Query', 'BatchWriteItem']);

    // แจ้งเตือนเมื่องานดึงข้อมูลล้มเหลว (ระบบทำงานเองทุกวัน ถ้าพังเงียบ ๆ ข้อมูลจะหยุดอัปเดตโดยไม่มีใครรู้)
    // อีเมลผู้รับไม่ได้อยู่ในโค้ด: ผู้ใช้เพิ่ม subscription เองที่ SNS Console แล้วกดยืนยันจากอีเมล
    const alertTopic = new sns.Topic(this, 'AlertTopic', {
      displayName: 'Trading Copilot Alerts',
    });
    const ingestAlarm = new cloudwatch.Alarm(this, 'IngestErrorsAlarm', {
      alarmDescription: 'ดึงราคาหุ้นรายวันไม่สำเร็จ (ดูรายละเอียดใน CloudWatch Logs ของ IngestFn)',
      metric: ingestFn.metricErrors({ period: Duration.minutes(5), statistic: 'Sum' }),
      threshold: 1,
      evaluationPeriods: 1,
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
      // ไม่มีการเรียกใช้ (เช่นวันเสาร์-อาทิตย์) ไม่ถือว่าผิดปกติ
      treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
    });
    ingestAlarm.addAlarmAction(new cwActions.SnsAction(alertTopic));

    // ตั้งเวลาตามเขตเวลาของตลาดเอง (นิวยอร์กเปลี่ยนเวลาฤดูร้อน/หนาว Scheduler จัดการให้)
    // 17:30 = หลังราคาปิดออก (SET ~16:40, US 16:00) และเผื่อเวลาให้ Yahoo อัปเดต
    const ingestSchedules = [
      { id: 'IngestSetSchedule', market: 'SET', timeZone: 'Asia/Bangkok' },
      { id: 'IngestUsSchedule', market: 'US', timeZone: 'America/New_York' },
    ];
    for (const { id, market, timeZone } of ingestSchedules) {
      new scheduler.Schedule(this, id, {
        description: `ดึงราคาปิดหุ้นตลาด ${market} เก็บลง DynamoDB (จ.-ศ.)`,
        schedule: scheduler.ScheduleExpression.cron({
          minute: '30',
          hour: '17',
          weekDay: 'MON-FRI',
          timeZone: TimeZone.of(timeZone),
        }),
        target: new targets.LambdaInvoke(ingestFn, {
          input: scheduler.ScheduleTargetInput.fromObject({ market }),
          // ดึงซ้ำได้ไม่เสียหาย (เขียนทับวันเดิม) แต่ไม่ต้องลองนาน รอบถัดไปจะดึงย้อนหลังให้อยู่แล้ว
          retryAttempts: 2,
          maxEventAge: Duration.hours(1),
        }),
      });
    }

    // อ่านได้เฉพาะ parameter ตัวเดียวนี้ (key aws/ssm ที่ AWS จัดการให้ ไม่ต้องให้สิทธิ์ kms เพิ่ม)
    analyzeFn.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ['ssm:GetParameter'],
        resources: [
          this.formatArn({
            service: 'ssm',
            resource: 'parameter',
            resourceName: GEMINI_KEY_PARAM.slice(1),
          }),
        ],
      }),
    );

    const api = new HttpApi(this, 'HttpApi', {
      createDefaultStage: false,
      corsPreflight: {
        allowOrigins: props.allowedOrigins,
        allowMethods: [CorsHttpMethod.GET, CorsHttpMethod.POST, CorsHttpMethod.DELETE],
        allowHeaders: ['content-type'],
        maxAge: Duration.hours(1),
      },
    });

    // จำกัดจำนวนคำขอ กันคนยิง URL จนเสียเงินหรือโดน Yahoo บล็อก
    const stage = api.addStage('DefaultStage', {
      stageName: '$default',
      autoDeploy: true,
      throttle: { rateLimit: 5, burstLimit: 10 },
    });

    api.addRoutes({
      path: '/ai/quotes',
      methods: [HttpMethod.GET],
      integration: new HttpLambdaIntegration('QuotesIntegration', quotesFn),
    });

    const analyzeRoutes = api.addRoutes({
      path: '/ai/analyze',
      methods: [HttpMethod.GET],
      integration: new HttpLambdaIntegration('AnalyzeIntegration', analyzeFn),
    });

    api.addRoutes({
      path: '/ai/history',
      methods: [HttpMethod.GET],
      integration: new HttpLambdaIntegration('HistoryIntegration', historyFn),
    });

    const searchRoutes = api.addRoutes({
      path: '/ai/search',
      methods: [HttpMethod.GET],
      integration: new HttpLambdaIntegration('SearchIntegration', searchFn),
    });

    const watchlistIntegration = new HttpLambdaIntegration('WatchlistIntegration', watchlistFn);
    const watchlistRoutes = [
      ...api.addRoutes({
        path: '/ai/watchlist',
        methods: [HttpMethod.GET, HttpMethod.POST],
        integration: watchlistIntegration,
      }),
      ...api.addRoutes({
        path: '/ai/watchlist/{symbol}',
        methods: [HttpMethod.DELETE],
        integration: watchlistIntegration,
      }),
    ];

    // route วิเคราะห์เรียก Gemini ซึ่งมีโควตาจำกัด จึงจำกัดเข้มกว่าทั้ง stage
    // route ที่แก้ watchlist ยังไม่มี login (Sprint 2) จึงจำกัดความถี่ไว้ต่ำ
    // L2 ยังตั้ง throttle ราย route ไม่ได้ จึงตั้งที่ CfnStage โดยตรง
    // ช่องนี้เป็น JSON ที่ส่งไปตรง ๆ ชื่อฟิลด์ต้องขึ้นต้นตัวใหญ่ตามที่ CloudFormation กำหนด
    (stage.node.defaultChild as CfnStage).routeSettings = {
      'GET /ai/analyze': { ThrottlingRateLimit: 1, ThrottlingBurstLimit: 3 },
      'POST /ai/watchlist': { ThrottlingRateLimit: 1, ThrottlingBurstLimit: 2 },
      'DELETE /ai/watchlist/{symbol}': { ThrottlingRateLimit: 1, ThrottlingBurstLimit: 2 },
      // ค้นหาตามที่พิมพ์ (หน้าเว็บรอหยุดพิมพ์ก่อน) กันการยิงถี่จน Yahoo บล็อก
      'GET /ai/search': { ThrottlingRateLimit: 2, ThrottlingBurstLimit: 5 },
    };
    // route ต้องมีอยู่ก่อน ไม่งั้น stage อ้างถึง route key ที่ยังไม่ถูกสร้าง
    stage.node.addDependency(...analyzeRoutes, ...watchlistRoutes, ...searchRoutes);

    new CfnOutput(this, 'QuotesUrl', { value: `${stage.url}ai/quotes` });
    new CfnOutput(this, 'WatchlistUrl', { value: `${stage.url}ai/watchlist` });
    new CfnOutput(this, 'TableName', { value: table.tableName });
    new CfnOutput(this, 'IngestFunctionName', { value: ingestFn.functionName });
    new CfnOutput(this, 'AlertTopicName', { value: alertTopic.topicName });
    new CfnOutput(this, 'AnalyzeUrl', { value: `${stage.url}ai/analyze?symbol=PTT.BK` });
  }
}
