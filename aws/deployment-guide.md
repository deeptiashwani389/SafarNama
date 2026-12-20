# SafarSync AWS Deployment Guide

## AWS Configuration

- Region: ap-southeast-2
- Backend: AWS Lambda
- API: Amazon API Gateway
- Database: Amazon DynamoDB

## Deployment Steps

1. Create required DynamoDB tables.
2. Create Lambda functions.
3. Configure Lambda execution roles and permissions.
4. Deploy Lambda functions.
5. Configure API Gateway routes.
6. Integrate routes with corresponding Lambda functions.
7. Enable CORS.
8. Deploy API Gateway.
9. Update frontend API base URL.
10. Test all endpoints.

## Frontend Configuration

API Base URL:

https://76s8tjieo1.execute-api.ap-southeast-2.amazonaws.com/

## Testing

Verify:
- User registration
- Trip creation and search
- Trip matching
- Room creation and joining
- Room chat
- Leaving a room
- Reached status