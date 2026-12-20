import json, boto3

ses = boto3.client("ses", region_name="ap-southeast-2")
SENDER = "deeptiashwani389@gmail.com"   # SES mein jo verify kiya wahi

def lambda_handler(event, context):
    to = event.get("to", SENDER)
    ses.send_email(
        Source=SENDER,
        Destination={"ToAddresses": [to]},
        Message={
            "Subject": {"Data": "Ghar Wapsi test"},
            "Body": {"Text": {"Data": "Hi! SES se mail chal raha hai."}},
        },
    )
    return {"statusCode": 200, "body": json.dumps({"sent": to})}