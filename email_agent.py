"""
AI 邮件助手 - 自动识别需要回复的邮件并生成草稿
"""
import json
import sys
import os
import subprocess
from datetime import datetime, timezone, timedelta

sys.path.insert(0, r'C:\Users\、\AppData\Local\hermes\skills\productivity\google-workspace\scripts')
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

TOKEN_PATH = r'C:\Users\、\AppData\Local\hermes\google_token.json'
MY_EMAIL = 'xinyu2208@gmail.com'
MY_NAME = 'Shuyu'

# 营销/自动发件人域名，直接跳过
SKIP_DOMAINS = [
    'linkedin.com', 'noreply', 'no-reply', 'notification', 'newsletter',
    'mailer', 'info@', 'support@', 'admin@', 'donotreply',
    'instagram.com', 'binance.com', 'grammarly.com', 'nvidia.com',
    'apple.com', 'btcmedia.org', 'substack.com', 'quizlet.com',
    'ttmik', 'emeritus.org', 'coursera.org', 'mit.edu',
    'harvard', 'upenn.edu', 'deeplearning.ai', 'reddit'
]

def get_service():
    with open(TOKEN_PATH) as f:
        token_data = json.load(f)
    creds = Credentials(
        token=token_data.get('token'),
        refresh_token=token_data.get('refresh_token'),
        token_uri='https://oauth2.googleapis.com/token',
        client_id=token_data.get('client_id'),
        client_secret=token_data.get('client_secret'),
    )
    creds.refresh(Request())
    return build('gmail', 'v1', credentials=creds)

def is_automated(from_addr):
    from_lower = from_addr.lower()
    return any(d in from_lower for d in SKIP_DOMAINS)

def get_recent_unprocessed(service, hours=24):
    """获取最近N小时未处理的邮件（无 AI_PROCESSED 标签）"""
    after = int((datetime.now(timezone.utc) - timedelta(hours=hours)).timestamp())
    resp = service.users().messages().list(
        userId='me',
        q=f'in:inbox after:{after} -label:AI已处理',
        maxResults=20
    ).execute()
    return resp.get('messages', [])

def get_email_content(service, msg_id):
    msg = service.users().messages().get(
        userId='me', id=msg_id, format='full'
    ).execute()

    headers = {h['name']: h['value'] for h in msg['payload']['headers']}
    subject = headers.get('Subject', '(无主题)')
    from_addr = headers.get('From', '')
    date = headers.get('Date', '')

    # 提取纯文本正文
    body = ''
    def extract_body(part):
        nonlocal body
        if part.get('mimeType') == 'text/plain' and 'data' in part.get('body', {}):
            import base64
            body = base64.urlsafe_b64decode(part['body']['data']).decode('utf-8', errors='ignore')
        for p in part.get('parts', []):
            extract_body(p)

    extract_body(msg['payload'])
    return {
        'id': msg_id,
        'subject': subject,
        'from': from_addr,
        'date': date,
        'body': body[:1500]  # 限制长度
    }

def llm_analyze(email):
    """调用 Hermes LLM 分析邮件并生成回复草稿"""
    prompt = f"""分析以下邮件，判断是否需要回复，如需要则生成个性化中文回复草稿。

发件人: {email['from']}
主题: {email['subject']}
日期: {email['date']}
正文:
{email['body']}

请用JSON格式回复：
{{
  "needs_reply": true/false,
  "reason": "判断原因",
  "priority": "high/medium/low",
  "draft": "回复草稿内容（如不需要回复则为空字符串）"
}}

判断标准：
- 真人发送的邮件（非自动化）且期待回复 -> needs_reply: true
- 招聘邀请、合作咨询、朋友联系 -> needs_reply: true  
- 营销推送、通知、订阅邮件 -> needs_reply: false
- 草稿要用中文，署名用 {MY_NAME}"""

    result = subprocess.run(
        ['hermes', '-z', prompt],
        capture_output=True, text=True, timeout=30
    )
    try:
        # 提取 JSON
        output = result.stdout
        start = output.find('{')
        end = output.rfind('}') + 1
        return json.loads(output[start:end])
    except Exception:
        return {'needs_reply': False, 'reason': 'LLM解析失败', 'priority': 'low', 'draft': ''}

def save_draft(service, email, draft_body):
    """将回复草稿保存到 Gmail 草稿箱"""
    import base64
    from email.mime.text import MIMEText

    # 提取回复地址
    reply_to = email['from']

    msg = MIMEText(draft_body, 'plain', 'utf-8')
    msg['To'] = reply_to
    msg['Subject'] = f"Re: {email['subject']}"
    msg['From'] = MY_EMAIL

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    service.users().drafts().create(
        userId='me',
        body={'message': {'raw': raw, 'threadId': email.get('threadId', '')}}
    ).execute()
    print(f"  [草稿已保存] Re: {email['subject'][:50]}")

def mark_processed(service, msg_id):
    """打上 AI已处理 标签"""
    # 先确保标签存在
    labels = service.users().labels().list(userId='me').execute()['labels']
    label_id = next((l['id'] for l in labels if l['name'] == 'AI已处理'), None)
    if not label_id:
        result = service.users().labels().create(userId='me', body={'name': 'AI已处理'}).execute()
        label_id = result['id']
    service.users().messages().modify(
        userId='me', id=msg_id,
        body={'addLabelIds': [label_id]}
    ).execute()

def main():
    print(f"\n=== AI 邮件助手运行 {datetime.now().strftime('%Y-%m-%d %H:%M')} ===")
    service = get_service()
    messages = get_recent_unprocessed(service)
    print(f"发现 {len(messages)} 封待处理邮件")

    replied = 0
    skipped = 0

    for m in messages:
        email = get_email_content(service, m['id'])
        print(f"\n处理: {email['subject'][:50]} | {email['from'][:40]}")

        if is_automated(email['from']):
            print(f"  [跳过] 自动化邮件")
            mark_processed(service, m['id'])
            skipped += 1
            continue

        analysis = llm_analyze(email)
        print(f"  [分析] 需要回复: {analysis['needs_reply']} | 优先级: {analysis.get('priority')} | {analysis['reason'][:50]}")

        if analysis['needs_reply'] and analysis.get('draft'):
            save_draft(service, email, analysis['draft'])
            replied += 1

        mark_processed(service, m['id'])

    print(f"\n完成: 生成草稿 {replied} 封，跳过 {skipped} 封")

if __name__ == '__main__':
    main()
