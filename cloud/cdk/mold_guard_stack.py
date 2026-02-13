from aws_cdk import (
    Stack,
    Duration,
    RemovalPolicy,
    CfnOutput,
    CfnParameter,
    aws_dynamodb as dynamodb,
    aws_lambda as _lambda,
    aws_apigateway as apigw,
    aws_iot as iot,
    aws_iam as iam,
    aws_cognito as cognito,
    aws_sns as sns,
    aws_sns_subscriptions as subs,
)
from constructs import Construct


# This stack creates all cloud resources for MoldGuard.
class MoldGuardStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs):
        super().__init__(scope, construct_id, **kwargs)

        # Thing name parameter so deploy can target the right IoT thing.
        thing_name_param = CfnParameter(
            self,
            "ThingName",
            type="String",
            default="MoldGuardBathroom01",
            description="IoT Thing allowed for shadow updates from API.",
        )

        # DynamoDB table to store telemetry per thing and timestamp.
        table = dynamodb.Table(
            self, "TelemetryTable",
            partition_key=dynamodb.Attribute(name="thingName", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="ts", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            encryption=dynamodb.TableEncryption.AWS_MANAGED,
            removal_policy=RemovalPolicy.DESTROY
        )

        # SNS topic for email alerts.
        alerts_topic = sns.Topic(self, "MoldAlertsTopic")
        alerts_topic.add_subscription(subs.EmailSubscription("seayaltr2908@gmail.com"))

        # Lambda that writes telemetry and sends alerts.
        ingest_fn = _lambda.Function(
            self, "IngestToDynamoFn",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="ingest_to_dynamo.handler",
            code=_lambda.Code.from_asset("../lambda"),
            timeout=Duration.seconds(10),
            environment={
                "TABLE_NAME": table.table_name,
                "ALERTS_TOPIC_ARN": alerts_topic.topic_arn
            }
        )
        table.grant_write_data(ingest_fn)
        alerts_topic.grant_publish(ingest_fn)

        # IoT rule pipes MQTT telemetry into ingest lambda.
        iot.CfnTopicRule(
            self, "TelemetryRule",
            topic_rule_payload=iot.CfnTopicRule.TopicRulePayloadProperty(
                sql="SELECT * FROM 'moldguard/telemetry'",
                aws_iot_sql_version="2016-03-23",
                actions=[
                    iot.CfnTopicRule.ActionProperty(
                        lambda_=iot.CfnTopicRule.LambdaActionProperty(
                            function_arn=ingest_fn.function_arn
                        )
                    )
                ],
                rule_disabled=False
            )
        )

        # Let IoT rule invoke ingest lambda.
        ingest_fn.add_permission(
            "AllowIotInvoke",
            principal=iam.ServicePrincipal("iot.amazonaws.com"),
            action="lambda:InvokeFunction"
        )

        # Cognito user pool for app login.
        user_pool = cognito.UserPool(
            self, "MoldGuardUsers",
            self_sign_up_enabled=True,
            sign_in_aliases=cognito.SignInAliases(email=True),
            password_policy=cognito.PasswordPolicy(
                min_length=8,
                require_lowercase=True,
                require_uppercase=True,
                require_digits=True
            )
        )
        user_pool_client = cognito.UserPoolClient(
            self, "MoldGuardUserPoolClient",
            user_pool=user_pool,
            auth_flows=cognito.AuthFlow(user_password=True, user_srp=True)
        )

        # Lambda for latest reading endpoint.
        get_latest_fn = _lambda.Function(
            self, "ApiGetLatestFn",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="api_get_latest.handler",
            code=_lambda.Code.from_asset("../lambda"),
            timeout=Duration.seconds(10),
            environment={"TABLE_NAME": table.table_name}
        )
        table.grant_read_data(get_latest_fn)

        # Lambda for time-range endpoint.
        get_range_fn = _lambda.Function(
            self, "ApiGetRangeFn",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="api_get_range.handler",
            code=_lambda.Code.from_asset("../lambda"),
            timeout=Duration.seconds(10),
            environment={"TABLE_NAME": table.table_name}
        )
        table.grant_read_data(get_range_fn)

        # Lambda to update IoT thing shadow from UI settings.
        update_shadow_fn = _lambda.Function(
            self, "ApiUpdateShadowFn",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="api_update_shadow.handler",
            code=_lambda.Code.from_asset("../lambda"),
            timeout=Duration.seconds(10),
            environment={}
        )
        # Limit shadow update permission to the chosen thing.
        update_shadow_fn.add_to_role_policy(
            iam.PolicyStatement(
                actions=["iot:UpdateThingShadow"],
                resources=[
                    f"arn:aws:iot:{self.region}:{self.account}:thing/{thing_name_param.value_as_string}"
                ],
            )
        )

        # API Gateway with CORS enabled.
        api = apigw.RestApi(self, "MoldGuardApi", default_cors_preflight_options=apigw.CorsOptions(
            allow_origins=apigw.Cors.ALL_ORIGINS,
            allow_methods=["GET", "POST", "OPTIONS"]
        ))

        # Cognito authorizer for protected routes.
        authorizer = apigw.CognitoUserPoolsAuthorizer(self, "CognitoAuthorizer", cognito_user_pools=[user_pool])

        # API paths.
        telemetry = api.root.add_resource("telemetry")
        latest = telemetry.add_resource("latest")
        rng = telemetry.add_resource("range")
        shadow = api.root.add_resource("shadow").add_resource("update")

        # GET latest telemetry.
        latest.add_method(
            "GET",
            apigw.LambdaIntegration(get_latest_fn),
            authorization_type=apigw.AuthorizationType.COGNITO,
            authorizer=authorizer
        )

        # GET telemetry range.
        rng.add_method(
            "GET",
            apigw.LambdaIntegration(get_range_fn),
            authorization_type=apigw.AuthorizationType.COGNITO,
            authorizer=authorizer
        )

        # POST shadow update.
        shadow.add_method(
            "POST",
            apigw.LambdaIntegration(update_shadow_fn),
            authorization_type=apigw.AuthorizationType.COGNITO,
            authorizer=authorizer
        )

        # Stack outputs for frontend setup and debugging.
        CfnOutput(self, "ApiBaseUrl", value=api.url.rstrip("/"))
        CfnOutput(self, "CognitoUserPoolId", value=user_pool.user_pool_id)
        CfnOutput(self, "CognitoUserPoolClientId", value=user_pool_client.user_pool_client_id)
        CfnOutput(self, "TelemetryTableName", value=table.table_name)
        CfnOutput(self, "AlertsTopicArn", value=alerts_topic.topic_arn)
