"""Keep local SMS credentials out of the offline regression suite."""
import os

for variable in ("SMS_PROVIDER","MSG91_AUTH_KEY","MSG91_WIDGET_ID","MSG91_WIDGET_TOKEN",
                 "MSG91_TEMPLATE_ID","SWARSETU_PHONE_KEY","SWARSETU_REQUIRE_OTP"):
    os.environ[variable]=""
