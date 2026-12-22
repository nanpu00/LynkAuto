"""应用常量与默认配置"""

import os


# ---------------------------------------------------------------- 常量

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APP_NAME = "LynkAuto"
OAUTH_BASE = "https://app-services.lynkco.com.cn"
API_BASE = "https://app-api-gw-toc.lynkco.com"

REFRESH_PATH = "/auth/login/refresh"
EP_SIGN_INFO = "/up/api/v1/user/sign/day/info"
EP_SIGN_CALENDAR = "/up/api/v1/user/sign/sign/info"
EP_SIGN_CARD = "/up/api/v1/userReward/getContinueDaysAndSignCard"
EP_SIGN_SECURED = "/up/api/v1/user/sign/upgrade/secured"
EP_SIGN_UPGRADE = "/up/api/v1/user/sign/upgrade"
EP_SIGN_OLD = "/up/api/v1/user/sign"
EP_SIGN_SECRET = "/app/signature/secret"
EP_TASKS_ENERGY = "/up/api/v1/user/collection/detail/energy"
EP_MY_ENERGY = "/app/energy/myEnergy"
EP_EXPLORE_LIST = "/app/explore/home-page/v3/list"
EP_SHARE_CODE = "/app/v1/task/getShareCode"
EP_SHARE_REPORTING = "/app/v1/task/reporting"
EP_SHARE_COUNT = "/app/explore/home-page/article/countingservice/add"
EP_SHARE_VIEW = "/app/v1/task/shareReporting"
EP_USER_COUNT = "/wx-miniprogram/v2/user/manage/all/count"
EP_USER_INFO = "/wx-miniprogram/setUp/user/self/info"

CA_KEY = "204644386"
CA_SIGN_HEADERS = "X-Ca-Key,X-Ca-Timestamp,X-Ca-Nonce,X-Ca-Signature-Method"

NATIVE_KEY = "203760416"
NATIVE_APPCODE = "SWGeelyCode"

SHARE_PAGE = "https://h5.lynkco.com/app-h5/dist/web/pages/exploration/article/index.html"
SHARE_URL_TEMPLATE = SHARE_PAGE + "?id={cid}&isShare={is_share}&shareCode={code}"
DEFAULT_CONTENT_ID = "2072260486405246976"
TASK_ID_SIGN = "8"
TASK_ID_SHARE = "10"

TASK_SIGN_NAME = "LynkAuto_Sign"
TASK_SHARE_NAME = "LynkAuto_Share"

PUSH_TYPES = {
    "wecom": "企业微信机器人",
    "dingtalk": "钉钉机器人",
    "feishu": "飞书机器人",
    "pushplus": "PushPlus",
    "serverchan": "Server酱",
    "bark": "Bark",
    "custom": "自定义 Webhook",
}

DEFAULT_CONFIG = {
    "schedule": {"enabled": os.name == "nt", "sign_time": "09:00", "share_time": "09:20"},
    "push": {"enabled": False, "type": "wecom", "target": ""},
    "share_content_id": "",
    "tasks": {
        "sign": {"name": TASK_SIGN_NAME, "time": "", "registered": False, "error": ""},
        "share": {"name": TASK_SHARE_NAME, "time": "", "registered": False, "error": ""},
    },
}
