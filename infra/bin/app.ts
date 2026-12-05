import { App, Tags } from 'aws-cdk-lib';
import { ApiStack } from '../lib/api-stack';

const app = new App();

// โดเมนที่เรียก API ได้ (CORS) ตั้งใน cdk.json คั่นด้วย comma
const allowedOrigins = String(app.node.tryGetContext('allowedOrigins') ?? '')
  .split(',')
  .map((origin) => origin.trim())
  .filter(Boolean);

const apiStack = new ApiStack(app, 'TradingCopilotApi', {
  // AWS Project ของบัญชีนี้ล็อกไว้ที่ซิดนีย์ (เปลี่ยน region ของ project ไม่ได้)
  env: { account: process.env.CDK_DEFAULT_ACCOUNT, region: 'ap-southeast-2' },
  allowedOrigins,
});

Tags.of(apiStack).add('Project', 'TradingCopilot');
