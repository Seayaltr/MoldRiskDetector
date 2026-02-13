#!/usr/bin/env python3
# Start the CDK app.
import aws_cdk as cdk
from mold_guard_stack import MoldGuardStack

# Make app container.
app = cdk.App()
# Add our stack.
MoldGuardStack(app, "MoldGuardStack")
# Build CloudFormation output.
app.synth()
