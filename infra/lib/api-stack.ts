import * as path from 'node:path';
import { CfnOutput, Duration, RemovalPolicy, Stack, type StackProps } from 'aws-cdk-lib';
import { CorsHttpMethod, HttpApi, HttpMethod } from 'aws-cdk-lib/aws-apigatewayv2';
import { HttpLambdaIntegration } from 'aws-cdk-lib/aws-apigatewayv2-integrations';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as logs from 'aws-cdk-lib/aws-logs';
import type { Construct } from 'constructs';

export interface ApiStackProps extends StackProps {
  allowedOrigins: string[];
}

const AI_APP_DIR = path.join(__dirname, '../../apps/ai');

export class ApiStack extends Stack {
  constructor(scope: Construct, id: string, props: ApiStackProps) {
    super(scope, id, props);

    // package โค้ด Python + ไลบรารีใน container Linux ของ Lambda (ต้องเปิด Docker)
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
            'cp -r src/copilot_ai /asset-output/',
          ].join(' && '),
        ],
      },
    });

    const quotesFn = new lambda.Function(this, 'QuotesFn', {
      runtime: lambda.Runtime.PYTHON_3_12,
      architecture: lambda.Architecture.X86_64,
      handler: 'copilot_ai.handlers.quotes.handler',
      code: aiCode,
      memorySize: 512,
      timeout: Duration.seconds(30),
      logGroup: new logs.LogGroup(this, 'QuotesFnLogs', {
        retention: logs.RetentionDays.TWO_WEEKS,
        removalPolicy: RemovalPolicy.DESTROY,
      }),
    });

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

    new CfnOutput(this, 'QuotesUrl', { value: `${stage.url}ai/quotes` });
  }
}
