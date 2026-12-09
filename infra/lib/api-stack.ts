import * as path from 'node:path';
import { CfnOutput, Duration, RemovalPolicy, Stack, type StackProps } from 'aws-cdk-lib';
import { CfnStage, CorsHttpMethod, HttpApi, HttpMethod } from 'aws-cdk-lib/aws-apigatewayv2';
import { HttpLambdaIntegration } from 'aws-cdk-lib/aws-apigatewayv2-integrations';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as logs from 'aws-cdk-lib/aws-logs';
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
      logGroup: logGroup('QuotesFnLogs'),
    });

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
        GEMINI_API_KEY_PARAM: GEMINI_KEY_PARAM,
        LLM_MODELS: 'gemini/gemini-3.5-flash-lite,gemini/gemini-3.1-flash-lite',
      },
      logGroup: logGroup('AnalyzeFnLogs'),
    });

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
        allowMethods: [CorsHttpMethod.GET],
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

    // route วิเคราะห์เรียก Gemini ซึ่งมีโควตาจำกัด จึงจำกัดเข้มกว่าทั้ง stage
    // L2 ยังตั้ง throttle ราย route ไม่ได้ จึงตั้งที่ CfnStage โดยตรง
    // ช่องนี้เป็น JSON ที่ส่งไปตรง ๆ ชื่อฟิลด์ต้องขึ้นต้นตัวใหญ่ตามที่ CloudFormation กำหนด
    (stage.node.defaultChild as CfnStage).routeSettings = {
      'GET /ai/analyze': { ThrottlingRateLimit: 1, ThrottlingBurstLimit: 3 },
    };
    // route ต้องมีอยู่ก่อน ไม่งั้น stage อ้างถึง route key ที่ยังไม่ถูกสร้าง
    stage.node.addDependency(...analyzeRoutes);

    new CfnOutput(this, 'QuotesUrl', { value: `${stage.url}ai/quotes` });
    new CfnOutput(this, 'AnalyzeUrl', { value: `${stage.url}ai/analyze?symbol=PTT.BK` });
  }
}
