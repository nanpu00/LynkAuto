"""桌面、命令行与 Android 共用的业务接口。"""

import sys

from lynkauto.services.defaults import (
    API_BASE, APP_NAME, CA_KEY, CA_SIGN_HEADERS, DEFAULT_CONFIG, DEFAULT_CONTENT_ID,
    EP_EXPLORE_LIST, EP_MY_ENERGY, EP_SHARE_CODE, EP_SHARE_COUNT, EP_SHARE_REPORTING,
    EP_SHARE_VIEW, EP_SIGN_CALENDAR, EP_SIGN_CARD, EP_SIGN_INFO, EP_SIGN_OLD, EP_SIGN_SECRET,
    EP_SIGN_SECURED, EP_SIGN_UPGRADE, EP_TASKS_ENERGY, EP_USER_COUNT, EP_USER_INFO,
    NATIVE_APPCODE, NATIVE_KEY, OAUTH_BASE, PROJECT_ROOT, PUSH_TYPES, REFRESH_PATH,
    SHARE_PAGE, SHARE_URL_TEMPLATE, TASK_ID_SHARE, TASK_ID_SIGN, TASK_SHARE_NAME,
    TASK_SIGN_NAME,
)
from lynkauto.services.storage import (
    LOG_LOCK, _deep_merge, _session_from_raw, _signing_secret, data_path, get_data_dir,
    load_config, load_session, load_state, log, mask, normalize_token, now_str, parse_expiry,
    read_json, record_result, resource_path, roll_state_day, save_config, save_session,
    save_state, session_ready, today_str, token_remaining_seconds, write_json,
)
from lynkauto.services.transport import (
    _urllib_json, build_h5_signature, build_native_headers, h5_json, native_json,
)
from lynkauto.services.sessions import (
    _ScheduledSession, _query_with_session, _save_verified_session, ensure_token,
    refresh_session,
)
from lynkauto.services.queries import (
    get_calendar, get_energy_tasks, get_my_energy, get_sign_card, get_sign_day_info,
    get_user_counts, get_user_info,
)
from lynkauto.services.tasks import (
    action_share, action_sign, build_share_url, do_share_task, do_sign, get_sign_secret,
    pick_article,
)
from lynkauto.services.dashboard import clear_overview_cache, get_overview
from lynkauto.services.notifications import _urlopen_json, detect_push_type, send_push
from lynkauto.services.accounts import (
    _scan_wechat_auth, export_session, import_session, setup_from_memory,
)
from lynkauto.services.scheduling import (
    _ps_quote, _task_command, _valid_time, apply_schedule_and_save, install_schedule,
)
from lynkauto.services.runner import _expiry_notice, build_push_text, run_headless
from lynkauto.services.diagnostics import selftest


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        sys.exit(selftest())
    print("lynk_auto module")
