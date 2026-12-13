import asyncio
import logging
import os
import re
import shutil
from dataclasses import dataclass
from enum import Enum

import nest_asyncio
from agents import (
    Agent,
    RunContextWrapper,
    Runner,
    function_tool,
    trace,
)
from agents.mcp import MCPServerStdio
from dotenv import load_dotenv
from git import Repo
from pydantic import BaseModel

load_dotenv()

INTER_AGENT_MODEL = "gpt-5-mini"
FINAL_AGENT_MODEL = "gpt-5"
LOCAL_DIR = "./servers"
RESULTS_DIR = "android_based_manifests"
ATTEMPTS = 5


class AndroidPermission(str, Enum):
    ACCEPT_HANDOVER = "ACCEPT_HANDOVER"
    ACCESS_BACKGROUND_LOCATION = "ACCESS_BACKGROUND_LOCATION"
    ACCESS_BLOBS_ACROSS_USERS = "ACCESS_BLOBS_ACROSS_USERS"
    ACCESS_CHECKIN_PROPERTIES = "ACCESS_CHECKIN_PROPERTIES"
    ACCESS_COARSE_LOCATION = "ACCESS_COARSE_LOCATION"
    ACCESS_FINE_LOCATION = "ACCESS_FINE_LOCATION"
    ACCESS_HIDDEN_PROFILES = "ACCESS_HIDDEN_PROFILES"
    ACCESS_LAUNCHER_DATA = "ACCESS_LAUNCHER_DATA"
    ACCESS_LOCATION_EXTRA_COMMANDS = "ACCESS_LOCATION_EXTRA_COMMANDS"
    ACCESS_MEDIA_LOCATION = "ACCESS_MEDIA_LOCATION"
    ACCESS_NETWORK_STATE = "ACCESS_NETWORK_STATE"
    ACCESS_NOTIFICATION_POLICY = "ACCESS_NOTIFICATION_POLICY"
    ACCESS_WIFI_STATE = "ACCESS_WIFI_STATE"
    ACCOUNT_MANAGER = "ACCOUNT_MANAGER"
    ACTIVITY_RECOGNITION = "ACTIVITY_RECOGNITION"
    ADD_VOICEMAIL = "ADD_VOICEMAIL"
    ANSWER_PHONE_CALLS = "ANSWER_PHONE_CALLS"
    APPLY_PICTURE_PROFILE = "APPLY_PICTURE_PROFILE"
    BATTERY_STATS = "BATTERY_STATS"
    BIND_ACCESSIBILITY_SERVICE = "BIND_ACCESSIBILITY_SERVICE"
    BIND_APPWIDGET = "BIND_APPWIDGET"
    BIND_APP_FUNCTION_SERVICE = "BIND_APP_FUNCTION_SERVICE"
    BIND_AUTOFILL_SERVICE = "BIND_AUTOFILL_SERVICE"
    BIND_CALL_REDIRECTION_SERVICE = "BIND_CALL_REDIRECTION_SERVICE"
    BIND_CARRIER_MESSAGING_CLIENT_SERVICE = "BIND_CARRIER_MESSAGING_CLIENT_SERVICE"
    BIND_CARRIER_MESSAGING_SERVICE = "BIND_CARRIER_MESSAGING_SERVICE"
    BIND_CARRIER_SERVICES = "BIND_CARRIER_SERVICES"
    BIND_CHOOSER_TARGET_SERVICE = "BIND_CHOOSER_TARGET_SERVICE"
    BIND_COMPANION_DEVICE_SERVICE = "BIND_COMPANION_DEVICE_SERVICE"
    BIND_CONDITION_PROVIDER_SERVICE = "BIND_CONDITION_PROVIDER_SERVICE"
    BIND_CONTROLS = "BIND_CONTROLS"
    BIND_CREDENTIAL_PROVIDER_SERVICE = "BIND_CREDENTIAL_PROVIDER_SERVICE"
    BIND_DEVICE_ADMIN = "BIND_DEVICE_ADMIN"
    BIND_DREAM_SERVICE = "BIND_DREAM_SERVICE"
    BIND_INCALL_SERVICE = "BIND_INCALL_SERVICE"
    BIND_INPUT_METHOD = "BIND_INPUT_METHOD"
    BIND_MIDI_DEVICE_SERVICE = "BIND_MIDI_DEVICE_SERVICE"
    BIND_NFC_SERVICE = "BIND_NFC_SERVICE"
    BIND_NOTIFICATION_LISTENER_SERVICE = "BIND_NOTIFICATION_LISTENER_SERVICE"
    BIND_PRINT_SERVICE = "BIND_PRINT_SERVICE"
    BIND_QUICK_ACCESS_WALLET_SERVICE = "BIND_QUICK_ACCESS_WALLET_SERVICE"
    BIND_QUICK_SETTINGS_TILE = "BIND_QUICK_SETTINGS_TILE"
    BIND_REMOTEVIEWS = "BIND_REMOTEVIEWS"
    BIND_SCREENING_SERVICE = "BIND_SCREENING_SERVICE"
    BIND_TELECOM_CONNECTION_SERVICE = "BIND_TELECOM_CONNECTION_SERVICE"
    BIND_TEXT_SERVICE = "BIND_TEXT_SERVICE"
    BIND_TV_AD_SERVICE = "BIND_TV_AD_SERVICE"
    BIND_TV_INPUT = "BIND_TV_INPUT"
    BIND_TV_INTERACTIVE_APP = "BIND_TV_INTERACTIVE_APP"
    BIND_VISUAL_VOICEMAIL_SERVICE = "BIND_VISUAL_VOICEMAIL_SERVICE"
    BIND_VOICE_INTERACTION = "BIND_VOICE_INTERACTION"
    BIND_VPN_SERVICE = "BIND_VPN_SERVICE"
    BIND_VR_LISTENER_SERVICE = "BIND_VR_LISTENER_SERVICE"
    BIND_WALLPAPER = "BIND_WALLPAPER"
    BLUETOOTH = "BLUETOOTH"
    BLUETOOTH_ADMIN = "BLUETOOTH_ADMIN"
    BLUETOOTH_ADVERTISE = "BLUETOOTH_ADVERTISE"
    BLUETOOTH_CONNECT = "BLUETOOTH_CONNECT"
    BLUETOOTH_PRIVILEGED = "BLUETOOTH_PRIVILEGED"
    BLUETOOTH_SCAN = "BLUETOOTH_SCAN"
    BODY_SENSORS = "BODY_SENSORS"
    BODY_SENSORS_BACKGROUND = "BODY_SENSORS_BACKGROUND"
    BROADCAST_PACKAGE_REMOVED = "BROADCAST_PACKAGE_REMOVED"
    BROADCAST_SMS = "BROADCAST_SMS"
    BROADCAST_STICKY = "BROADCAST_STICKY"
    BROADCAST_WAP_PUSH = "BROADCAST_WAP_PUSH"
    CALL_COMPANION_APP = "CALL_COMPANION_APP"
    CALL_PHONE = "CALL_PHONE"
    CALL_PRIVILEGED = "CALL_PRIVILEGED"
    CAMERA = "CAMERA"
    CAPTURE_AUDIO_OUTPUT = "CAPTURE_AUDIO_OUTPUT"
    CAPTURE_KEYBOARD = "CAPTURE_KEYBOARD"
    CHANGE_COMPONENT_ENABLED_STATE = "CHANGE_COMPONENT_ENABLED_STATE"
    CHANGE_CONFIGURATION = "CHANGE_CONFIGURATION"
    CHANGE_NETWORK_STATE = "CHANGE_NETWORK_STATE"
    CHANGE_WIFI_MULTICAST_STATE = "CHANGE_WIFI_MULTICAST_STATE"
    CHANGE_WIFI_STATE = "CHANGE_WIFI_STATE"
    CLEAR_APP_CACHE = "CLEAR_APP_CACHE"
    CONFIGURE_WIFI_DISPLAY = "CONFIGURE_WIFI_DISPLAY"
    CONTROL_LOCATION_UPDATES = "CONTROL_LOCATION_UPDATES"
    CREDENTIAL_MANAGER_QUERY_CANDIDATE_CREDENTIALS = (
        "CREDENTIAL_MANAGER_QUERY_CANDIDATE_CREDENTIALS"
    )
    CREDENTIAL_MANAGER_SET_ALLOWED_PROVIDERS = (
        "CREDENTIAL_MANAGER_SET_ALLOWED_PROVIDERS"
    )
    CREDENTIAL_MANAGER_SET_ORIGIN = "CREDENTIAL_MANAGER_SET_ORIGIN"
    DELETE_CACHE_FILES = "DELETE_CACHE_FILES"
    DELETE_PACKAGES = "DELETE_PACKAGES"
    DELIVER_COMPANION_MESSAGES = "DELIVER_COMPANION_MESSAGES"
    DETECT_SCREEN_CAPTURE = "DETECT_SCREEN_CAPTURE"
    DETECT_SCREEN_RECORDING = "DETECT_SCREEN_RECORDING"
    DIAGNOSTIC = "DIAGNOSTIC"
    DISABLE_KEYGUARD = "DISABLE_KEYGUARD"
    DUMP = "DUMP"
    ENFORCE_UPDATE_OWNERSHIP = "ENFORCE_UPDATE_OWNERSHIP"
    EXECUTE_APP_ACTION = "EXECUTE_APP_ACTION"
    EXECUTE_APP_FUNCTIONS = "EXECUTE_APP_FUNCTIONS"
    EXPAND_STATUS_BAR = "EXPAND_STATUS_BAR"
    FACTORY_TEST = "FACTORY_TEST"
    FOREGROUND_SERVICE = "FOREGROUND_SERVICE"
    FOREGROUND_SERVICE_CAMERA = "FOREGROUND_SERVICE_CAMERA"
    FOREGROUND_SERVICE_CONNECTED_DEVICE = "FOREGROUND_SERVICE_CONNECTED_DEVICE"
    FOREGROUND_SERVICE_DATA_SYNC = "FOREGROUND_SERVICE_DATA_SYNC"
    FOREGROUND_SERVICE_HEALTH = "FOREGROUND_SERVICE_HEALTH"
    FOREGROUND_SERVICE_LOCATION = "FOREGROUND_SERVICE_LOCATION"
    FOREGROUND_SERVICE_MEDIA_PLAYBACK = "FOREGROUND_SERVICE_MEDIA_PLAYBACK"
    FOREGROUND_SERVICE_MEDIA_PROCESSING = "FOREGROUND_SERVICE_MEDIA_PROCESSING"
    FOREGROUND_SERVICE_MEDIA_PROJECTION = "FOREGROUND_SERVICE_MEDIA_PROJECTION"
    FOREGROUND_SERVICE_MICROPHONE = "FOREGROUND_SERVICE_MICROPHONE"
    FOREGROUND_SERVICE_PHONE_CALL = "FOREGROUND_SERVICE_PHONE_CALL"
    FOREGROUND_SERVICE_REMOTE_MESSAGING = "FOREGROUND_SERVICE_REMOTE_MESSAGING"
    FOREGROUND_SERVICE_SPECIAL_USE = "FOREGROUND_SERVICE_SPECIAL_USE"
    FOREGROUND_SERVICE_SYSTEM_EXEMPTED = "FOREGROUND_SERVICE_SYSTEM_EXEMPTED"
    GET_ACCOUNTS = "GET_ACCOUNTS"
    GET_ACCOUNTS_PRIVILEGED = "GET_ACCOUNTS_PRIVILEGED"
    GET_PACKAGE_SIZE = "GET_PACKAGE_SIZE"
    GET_TASKS = "GET_TASKS"
    GLOBAL_SEARCH = "GLOBAL_SEARCH"
    HIDE_OVERLAY_WINDOWS = "HIDE_OVERLAY_WINDOWS"
    HIGH_SAMPLING_RATE_SENSORS = "HIGH_SAMPLING_RATE_SENSORS"
    INSTALL_LOCATION_PROVIDER = "INSTALL_LOCATION_PROVIDER"
    INSTALL_PACKAGES = "INSTALL_PACKAGES"
    INSTALL_SHORTCUT = "INSTALL_SHORTCUT"
    INSTANT_APP_FOREGROUND_SERVICE = "INSTANT_APP_FOREGROUND_SERVICE"
    INTERACT_ACROSS_PROFILES = "INTERACT_ACROSS_PROFILES"
    INTERNET = "INTERNET"
    KILL_BACKGROUND_PROCESSES = "KILL_BACKGROUND_PROCESSES"
    LAUNCH_CAPTURE_CONTENT_ACTIVITY_FOR_NOTE = (
        "LAUNCH_CAPTURE_CONTENT_ACTIVITY_FOR_NOTE"
    )
    LAUNCH_MULTI_PANE_SETTINGS_DEEP_LINK = "LAUNCH_MULTI_PANE_SETTINGS_DEEP_LINK"
    LOADER_USAGE_STATS = "LOADER_USAGE_STATS"
    LOCATION_HARDWARE = "LOCATION_HARDWARE"
    MANAGE_DEVICE_LOCK_STATE = "MANAGE_DEVICE_LOCK_STATE"
    MANAGE_DEVICE_POLICY_ACCESSIBILITY = "MANAGE_DEVICE_POLICY_ACCESSIBILITY"
    MANAGE_DEVICE_POLICY_ACCOUNT_MANAGEMENT = "MANAGE_DEVICE_POLICY_ACCOUNT_MANAGEMENT"
    MANAGE_DEVICE_POLICY_ACROSS_USERS = "MANAGE_DEVICE_POLICY_ACROSS_USERS"
    MANAGE_DEVICE_POLICY_ACROSS_USERS_FULL = "MANAGE_DEVICE_POLICY_ACROSS_USERS_FULL"
    MANAGE_DEVICE_POLICY_ACROSS_USERS_SECURITY_CRITICAL = (
        "MANAGE_DEVICE_POLICY_ACROSS_USERS_SECURITY_CRITICAL"
    )
    MANAGE_DEVICE_POLICY_AIRPLANE_MODE = "MANAGE_DEVICE_POLICY_AIRPLANE_MODE"
    MANAGE_DEVICE_POLICY_APPS_CONTROL = "MANAGE_DEVICE_POLICY_APPS_CONTROL"
    MANAGE_DEVICE_POLICY_APP_FUNCTIONS = "MANAGE_DEVICE_POLICY_APP_FUNCTIONS"
    MANAGE_DEVICE_POLICY_APP_RESTRICTIONS = "MANAGE_DEVICE_POLICY_APP_RESTRICTIONS"
    MANAGE_DEVICE_POLICY_APP_USER_DATA = "MANAGE_DEVICE_POLICY_APP_USER_DATA"
    MANAGE_DEVICE_POLICY_ASSIST_CONTENT = "MANAGE_DEVICE_POLICY_ASSIST_CONTENT"
    MANAGE_DEVICE_POLICY_AUDIO_OUTPUT = "MANAGE_DEVICE_POLICY_AUDIO_OUTPUT"
    MANAGE_DEVICE_POLICY_AUTOFILL = "MANAGE_DEVICE_POLICY_AUTOFILL"
    MANAGE_DEVICE_POLICY_BACKUP_SERVICE = "MANAGE_DEVICE_POLICY_BACKUP_SERVICE"
    MANAGE_DEVICE_POLICY_BLOCK_UNINSTALL = "MANAGE_DEVICE_POLICY_BLOCK_UNINSTALL"
    MANAGE_DEVICE_POLICY_BLUETOOTH = "MANAGE_DEVICE_POLICY_BLUETOOTH"
    MANAGE_DEVICE_POLICY_BUGREPORT = "MANAGE_DEVICE_POLICY_BUGREPORT"
    MANAGE_DEVICE_POLICY_CALLS = "MANAGE_DEVICE_POLICY_CALLS"
    MANAGE_DEVICE_POLICY_CAMERA = "MANAGE_DEVICE_POLICY_CAMERA"
    MANAGE_DEVICE_POLICY_CAMERA_TOGGLE = "MANAGE_DEVICE_POLICY_CAMERA_TOGGLE"
    MANAGE_DEVICE_POLICY_CERTIFICATES = "MANAGE_DEVICE_POLICY_CERTIFICATES"
    MANAGE_DEVICE_POLICY_COMMON_CRITERIA_MODE = (
        "MANAGE_DEVICE_POLICY_COMMON_CRITERIA_MODE"
    )
    MANAGE_DEVICE_POLICY_CONTENT_PROTECTION = "MANAGE_DEVICE_POLICY_CONTENT_PROTECTION"
    MANAGE_DEVICE_POLICY_DEBUGGING_FEATURES = "MANAGE_DEVICE_POLICY_DEBUGGING_FEATURES"
    MANAGE_DEVICE_POLICY_DEFAULT_SMS = "MANAGE_DEVICE_POLICY_DEFAULT_SMS"
    MANAGE_DEVICE_POLICY_DEVICE_IDENTIFIERS = "MANAGE_DEVICE_POLICY_DEVICE_IDENTIFIERS"
    MANAGE_DEVICE_POLICY_DISPLAY = "MANAGE_DEVICE_POLICY_DISPLAY"
    MANAGE_DEVICE_POLICY_FACTORY_RESET = "MANAGE_DEVICE_POLICY_FACTORY_RESET"
    MANAGE_DEVICE_POLICY_FUN = "MANAGE_DEVICE_POLICY_FUN"
    MANAGE_DEVICE_POLICY_INPUT_METHODS = "MANAGE_DEVICE_POLICY_INPUT_METHODS"
    MANAGE_DEVICE_POLICY_INSTALL_UNKNOWN_SOURCES = (
        "MANAGE_DEVICE_POLICY_INSTALL_UNKNOWN_SOURCES"
    )
    MANAGE_DEVICE_POLICY_KEEP_UNINSTALLED_PACKAGES = (
        "MANAGE_DEVICE_POLICY_KEEP_UNINSTALLED_PACKAGES"
    )
    MANAGE_DEVICE_POLICY_KEYGUARD = "MANAGE_DEVICE_POLICY_KEYGUARD"
    MANAGE_DEVICE_POLICY_LOCALE = "MANAGE_DEVICE_POLICY_LOCALE"
    MANAGE_DEVICE_POLICY_LOCATION = "MANAGE_DEVICE_POLICY_LOCATION"
    MANAGE_DEVICE_POLICY_LOCK = "MANAGE_DEVICE_POLICY_LOCK"
    MANAGE_DEVICE_POLICY_LOCK_CREDENTIALS = "MANAGE_DEVICE_POLICY_LOCK_CREDENTIALS"
    MANAGE_DEVICE_POLICY_LOCK_TASK = "MANAGE_DEVICE_POLICY_LOCK_TASK"
    MANAGE_DEVICE_POLICY_MANAGED_SUBSCRIPTIONS = (
        "MANAGE_DEVICE_POLICY_MANAGED_SUBSCRIPTIONS"
    )
    MANAGE_DEVICE_POLICY_METERED_DATA = "MANAGE_DEVICE_POLICY_METERED_DATA"
    MANAGE_DEVICE_POLICY_MICROPHONE = "MANAGE_DEVICE_POLICY_MICROPHONE"
    MANAGE_DEVICE_POLICY_MICROPHONE_TOGGLE = "MANAGE_DEVICE_POLICY_MICROPHONE_TOGGLE"
    MANAGE_DEVICE_POLICY_MOBILE_NETWORK = "MANAGE_DEVICE_POLICY_MOBILE_NETWORK"
    MANAGE_DEVICE_POLICY_MODIFY_USERS = "MANAGE_DEVICE_POLICY_MODIFY_USERS"
    MANAGE_DEVICE_POLICY_MTE = "MANAGE_DEVICE_POLICY_MTE"
    MANAGE_DEVICE_POLICY_NEARBY_COMMUNICATION = (
        "MANAGE_DEVICE_POLICY_NEARBY_COMMUNICATION"
    )
    MANAGE_DEVICE_POLICY_NETWORK_LOGGING = "MANAGE_DEVICE_POLICY_NETWORK_LOGGING"
    MANAGE_DEVICE_POLICY_ORGANIZATION_IDENTITY = (
        "MANAGE_DEVICE_POLICY_ORGANIZATION_IDENTITY"
    )
    MANAGE_DEVICE_POLICY_OVERRIDE_APN = "MANAGE_DEVICE_POLICY_OVERRIDE_APN"
    MANAGE_DEVICE_POLICY_PACKAGE_STATE = "MANAGE_DEVICE_POLICY_PACKAGE_STATE"
    MANAGE_DEVICE_POLICY_PHYSICAL_MEDIA = "MANAGE_DEVICE_POLICY_PHYSICAL_MEDIA"
    MANAGE_DEVICE_POLICY_PRINTING = "MANAGE_DEVICE_POLICY_PRINTING"
    MANAGE_DEVICE_POLICY_PRIVATE_DNS = "MANAGE_DEVICE_POLICY_PRIVATE_DNS"
    MANAGE_DEVICE_POLICY_PROFILES = "MANAGE_DEVICE_POLICY_PROFILES"
    MANAGE_DEVICE_POLICY_PROFILE_INTERACTION = (
        "MANAGE_DEVICE_POLICY_PROFILE_INTERACTION"
    )
    MANAGE_DEVICE_POLICY_PROXY = "MANAGE_DEVICE_POLICY_PROXY"
    MANAGE_DEVICE_POLICY_QUERY_SYSTEM_UPDATES = (
        "MANAGE_DEVICE_POLICY_QUERY_SYSTEM_UPDATES"
    )
    MANAGE_DEVICE_POLICY_RESET_PASSWORD = "MANAGE_DEVICE_POLICY_RESET_PASSWORD"
    MANAGE_DEVICE_POLICY_RESTRICT_PRIVATE_DNS = (
        "MANAGE_DEVICE_POLICY_RESTRICT_PRIVATE_DNS"
    )
    MANAGE_DEVICE_POLICY_RUNTIME_PERMISSIONS = (
        "MANAGE_DEVICE_POLICY_RUNTIME_PERMISSIONS"
    )
    MANAGE_DEVICE_POLICY_RUN_IN_BACKGROUND = "MANAGE_DEVICE_POLICY_RUN_IN_BACKGROUND"
    MANAGE_DEVICE_POLICY_SAFE_BOOT = "MANAGE_DEVICE_POLICY_SAFE_BOOT"
    MANAGE_DEVICE_POLICY_SCREEN_CAPTURE = "MANAGE_DEVICE_POLICY_SCREEN_CAPTURE"
    MANAGE_DEVICE_POLICY_SCREEN_CONTENT = "MANAGE_DEVICE_POLICY_SCREEN_CONTENT"
    MANAGE_DEVICE_POLICY_SECURITY_LOGGING = "MANAGE_DEVICE_POLICY_SECURITY_LOGGING"
    MANAGE_DEVICE_POLICY_SETTINGS = "MANAGE_DEVICE_POLICY_SETTINGS"
    MANAGE_DEVICE_POLICY_SMS = "MANAGE_DEVICE_POLICY_SMS"
    MANAGE_DEVICE_POLICY_STATUS_BAR = "MANAGE_DEVICE_POLICY_STATUS_BAR"
    MANAGE_DEVICE_POLICY_SUPPORT_MESSAGE = "MANAGE_DEVICE_POLICY_SUPPORT_MESSAGE"
    MANAGE_DEVICE_POLICY_SUSPEND_PERSONAL_APPS = (
        "MANAGE_DEVICE_POLICY_SUSPEND_PERSONAL_APPS"
    )
    MANAGE_DEVICE_POLICY_SYSTEM_APPS = "MANAGE_DEVICE_POLICY_SYSTEM_APPS"
    MANAGE_DEVICE_POLICY_SYSTEM_DIALOGS = "MANAGE_DEVICE_POLICY_SYSTEM_DIALOGS"
    MANAGE_DEVICE_POLICY_SYSTEM_UPDATES = "MANAGE_DEVICE_POLICY_SYSTEM_UPDATES"
    MANAGE_DEVICE_POLICY_THREAD_NETWORK = "MANAGE_DEVICE_POLICY_THREAD_NETWORK"
    MANAGE_DEVICE_POLICY_TIME = "MANAGE_DEVICE_POLICY_TIME"
    MANAGE_DEVICE_POLICY_USB_DATA_SIGNALLING = (
        "MANAGE_DEVICE_POLICY_USB_DATA_SIGNALLING"
    )
    MANAGE_DEVICE_POLICY_USB_FILE_TRANSFER = "MANAGE_DEVICE_POLICY_USB_FILE_TRANSFER"
    MANAGE_DEVICE_POLICY_USERS = "MANAGE_DEVICE_POLICY_USERS"
    MANAGE_DEVICE_POLICY_VPN = "MANAGE_DEVICE_POLICY_VPN"
    MANAGE_DEVICE_POLICY_WALLPAPER = "MANAGE_DEVICE_POLICY_WALLPAPER"
    MANAGE_DEVICE_POLICY_WIFI = "MANAGE_DEVICE_POLICY_WIFI"
    MANAGE_DEVICE_POLICY_WINDOWS = "MANAGE_DEVICE_POLICY_WINDOWS"
    MANAGE_DEVICE_POLICY_WIPE_DATA = "MANAGE_DEVICE_POLICY_WIPE_DATA"
    MANAGE_DOCUMENTS = "MANAGE_DOCUMENTS"
    MANAGE_EXTERNAL_STORAGE = "MANAGE_EXTERNAL_STORAGE"
    MANAGE_MEDIA = "MANAGE_MEDIA"
    MANAGE_ONGOING_CALLS = "MANAGE_ONGOING_CALLS"
    MANAGE_OWN_CALLS = "MANAGE_OWN_CALLS"
    MANAGE_WIFI_INTERFACES = "MANAGE_WIFI_INTERFACES"
    MANAGE_WIFI_NETWORK_SELECTION = "MANAGE_WIFI_NETWORK_SELECTION"
    MASTER_CLEAR = "MASTER_CLEAR"
    MEDIA_CONTENT_CONTROL = "MEDIA_CONTENT_CONTROL"
    MEDIA_ROUTING_CONTROL = "MEDIA_ROUTING_CONTROL"
    MODIFY_AUDIO_SETTINGS = "MODIFY_AUDIO_SETTINGS"
    MODIFY_PHONE_STATE = "MODIFY_PHONE_STATE"
    MOUNT_FORMAT_FILESYSTEMS = "MOUNT_FORMAT_FILESYSTEMS"
    MOUNT_UNMOUNT_FILESYSTEMS = "MOUNT_UNMOUNT_FILESYSTEMS"
    NEARBY_WIFI_DEVICES = "NEARBY_WIFI_DEVICES"
    NFC = "NFC"
    NFC_PREFERRED_PAYMENT_INFO = "NFC_PREFERRED_PAYMENT_INFO"
    NFC_TRANSACTION_EVENT = "NFC_TRANSACTION_EVENT"
    OVERRIDE_WIFI_CONFIG = "OVERRIDE_WIFI_CONFIG"
    PACKAGE_USAGE_STATS = "PACKAGE_USAGE_STATS"
    PERSISTENT_ACTIVITY = "PERSISTENT_ACTIVITY"
    POST_NOTIFICATIONS = "POST_NOTIFICATIONS"
    POST_PROMOTED_NOTIFICATIONS = "POST_PROMOTED_NOTIFICATIONS"
    PROCESS_OUTGOING_CALLS = "PROCESS_OUTGOING_CALLS"
    PROVIDE_OWN_AUTOFILL_SUGGESTIONS = "PROVIDE_OWN_AUTOFILL_SUGGESTIONS"
    PROVIDE_REMOTE_CREDENTIALS = "PROVIDE_REMOTE_CREDENTIALS"
    QUERY_ADVANCED_PROTECTION_MODE = "QUERY_ADVANCED_PROTECTION_MODE"
    QUERY_ALL_PACKAGES = "QUERY_ALL_PACKAGES"
    RANGING = "RANGING"
    READ_ASSISTANT_APP_SEARCH_DATA = "READ_ASSISTANT_APP_SEARCH_DATA"
    READ_BASIC_PHONE_STATE = "READ_BASIC_PHONE_STATE"
    READ_CALENDAR = "READ_CALENDAR"
    READ_CALL_LOG = "READ_CALL_LOG"
    READ_COLOR_ZONES = "READ_COLOR_ZONES"
    READ_CONTACTS = "READ_CONTACTS"
    READ_DROPBOX_DATA = "READ_DROPBOX_DATA"
    READ_EXTERNAL_STORAGE = "READ_EXTERNAL_STORAGE"
    READ_HOME_APP_SEARCH_DATA = "READ_HOME_APP_SEARCH_DATA"
    READ_INPUT_STATE = "READ_INPUT_STATE"
    READ_LOGS = "READ_LOGS"
    READ_MEDIA_AUDIO = "READ_MEDIA_AUDIO"
    READ_MEDIA_IMAGES = "READ_MEDIA_IMAGES"
    READ_MEDIA_VIDEO = "READ_MEDIA_VIDEO"
    READ_MEDIA_VISUAL_USER_SELECTED = "READ_MEDIA_VISUAL_USER_SELECTED"
    READ_NEARBY_STREAMING_POLICY = "READ_NEARBY_STREAMING_POLICY"
    READ_PHONE_NUMBERS = "READ_PHONE_NUMBERS"
    READ_PHONE_STATE = "READ_PHONE_STATE"
    READ_PRECISE_PHONE_STATE = "READ_PRECISE_PHONE_STATE"
    READ_SMS = "READ_SMS"
    READ_SYNC_SETTINGS = "READ_SYNC_SETTINGS"
    READ_SYNC_STATS = "READ_SYNC_STATS"
    READ_SYSTEM_PREFERENCES = "READ_SYSTEM_PREFERENCES"
    READ_VOICEMAIL = "READ_VOICEMAIL"
    REBOOT = "REBOOT"
    RECEIVE_BOOT_COMPLETED = "RECEIVE_BOOT_COMPLETED"
    RECEIVE_MMS = "RECEIVE_MMS"
    RECEIVE_SENSITIVE_NOTIFICATIONS = "RECEIVE_SENSITIVE_NOTIFICATIONS"
    RECEIVE_SMS = "RECEIVE_SMS"
    RECEIVE_WAP_PUSH = "RECEIVE_WAP_PUSH"
    RECORD_AUDIO = "RECORD_AUDIO"
    REORDER_TASKS = "REORDER_TASKS"
    REQUEST_COMPANION_PROFILE_APP_STREAMING = "REQUEST_COMPANION_PROFILE_APP_STREAMING"
    REQUEST_COMPANION_PROFILE_AUTOMOTIVE_PROJECTION = (
        "REQUEST_COMPANION_PROFILE_AUTOMOTIVE_PROJECTION"
    )
    REQUEST_COMPANION_PROFILE_COMPUTER = "REQUEST_COMPANION_PROFILE_COMPUTER"
    REQUEST_COMPANION_PROFILE_GLASSES = "REQUEST_COMPANION_PROFILE_GLASSES"
    REQUEST_COMPANION_PROFILE_NEARBY_DEVICE_STREAMING = (
        "REQUEST_COMPANION_PROFILE_NEARBY_DEVICE_STREAMING"
    )
    REQUEST_COMPANION_PROFILE_WATCH = "REQUEST_COMPANION_PROFILE_WATCH"
    REQUEST_COMPANION_RUN_IN_BACKGROUND = "REQUEST_COMPANION_RUN_IN_BACKGROUND"
    REQUEST_COMPANION_SELF_MANAGED = "REQUEST_COMPANION_SELF_MANAGED"
    REQUEST_COMPANION_START_FOREGROUND_SERVICES_FROM_BACKGROUND = (
        "REQUEST_COMPANION_START_FOREGROUND_SERVICES_FROM_BACKGROUND"
    )
    REQUEST_COMPANION_USE_DATA_IN_BACKGROUND = (
        "REQUEST_COMPANION_USE_DATA_IN_BACKGROUND"
    )
    REQUEST_DELETE_PACKAGES = "REQUEST_DELETE_PACKAGES"
    REQUEST_IGNORE_BATTERY_OPTIMIZATIONS = "REQUEST_IGNORE_BATTERY_OPTIMIZATIONS"
    REQUEST_INSTALL_PACKAGES = "REQUEST_INSTALL_PACKAGES"
    REQUEST_OBSERVE_COMPANION_DEVICE_PRESENCE = (
        "REQUEST_OBSERVE_COMPANION_DEVICE_PRESENCE"
    )
    REQUEST_OBSERVE_DEVICE_UUID_PRESENCE = "REQUEST_OBSERVE_DEVICE_UUID_PRESENCE"
    REQUEST_PASSWORD_COMPLEXITY = "REQUEST_PASSWORD_COMPLEXITY"
    RESTART_PACKAGES = "RESTART_PACKAGES"
    RUN_USER_INITIATED_JOBS = "RUN_USER_INITIATED_JOBS"
    SCHEDULE_EXACT_ALARM = "SCHEDULE_EXACT_ALARM"
    SEND_RESPOND_VIA_MESSAGE = "SEND_RESPOND_VIA_MESSAGE"
    SEND_SMS = "SEND_SMS"
    SET_ALARM = "SET_ALARM"
    SET_ALWAYS_FINISH = "SET_ALWAYS_FINISH"
    SET_ANIMATION_SCALE = "SET_ANIMATION_SCALE"
    SET_BIOMETRIC_DIALOG_ADVANCED = "SET_BIOMETRIC_DIALOG_ADVANCED"
    SET_DEBUG_APP = "SET_DEBUG_APP"
    SET_PREFERRED_APPLICATIONS = "SET_PREFERRED_APPLICATIONS"
    SET_PROCESS_LIMIT = "SET_PROCESS_LIMIT"
    SET_TIME = "SET_TIME"
    SET_TIME_ZONE = "SET_TIME_ZONE"
    SET_WALLPAPER = "SET_WALLPAPER"
    SET_WALLPAPER_HINTS = "SET_WALLPAPER_HINTS"
    SIGNAL_PERSISTENT_PROCESSES = "SIGNAL_PERSISTENT_PROCESSES"
    SMS_FINANCIAL_TRANSACTIONS = "SMS_FINANCIAL_TRANSACTIONS"
    START_FOREGROUND_SERVICES_FROM_BACKGROUND = (
        "START_FOREGROUND_SERVICES_FROM_BACKGROUND"
    )
    START_VIEW_APP_FEATURES = "START_VIEW_APP_FEATURES"
    START_VIEW_PERMISSION_USAGE = "START_VIEW_PERMISSION_USAGE"
    STATUS_BAR = "STATUS_BAR"
    SUBSCRIBE_TO_KEYGUARD_LOCKED_STATE = "SUBSCRIBE_TO_KEYGUARD_LOCKED_STATE"
    SYSTEM_ALERT_WINDOW = "SYSTEM_ALERT_WINDOW"
    TRANSMIT_IR = "TRANSMIT_IR"
    TURN_SCREEN_ON = "TURN_SCREEN_ON"
    TV_IMPLICIT_ENTER_PIP = "TV_IMPLICIT_ENTER_PIP"
    UNINSTALL_SHORTCUT = "UNINSTALL_SHORTCUT"
    UPDATE_DEVICE_STATS = "UPDATE_DEVICE_STATS"
    UPDATE_PACKAGES_WITHOUT_USER_ACTION = "UPDATE_PACKAGES_WITHOUT_USER_ACTION"
    USE_BIOMETRIC = "USE_BIOMETRIC"
    USE_EXACT_ALARM = "USE_EXACT_ALARM"
    USE_FINGERPRINT = "USE_FINGERPRINT"
    USE_FULL_SCREEN_INTENT = "USE_FULL_SCREEN_INTENT"
    USE_ICC_AUTH_WITH_DEVICE_IDENTIFIER = "USE_ICC_AUTH_WITH_DEVICE_IDENTIFIER"
    USE_SIP = "USE_SIP"
    UWB_RANGING = "UWB_RANGING"
    VIBRATE = "VIBRATE"
    WAKE_LOCK = "WAKE_LOCK"
    WRITE_APN_SETTINGS = "WRITE_APN_SETTINGS"
    WRITE_CALENDAR = "WRITE_CALENDAR"
    WRITE_CALL_LOG = "WRITE_CALL_LOG"
    WRITE_CONTACTS = "WRITE_CONTACTS"
    WRITE_EXTERNAL_STORAGE = "WRITE_EXTERNAL_STORAGE"
    WRITE_GSERVICES = "WRITE_GSERVICES"
    WRITE_SECURE_SETTINGS = "WRITE_SECURE_SETTINGS"
    WRITE_SETTINGS = "WRITE_SETTINGS"
    WRITE_SYNC_SETTINGS = "WRITE_SYNC_SETTINGS"
    WRITE_SYSTEM_PREFERENCES = "WRITE_SYSTEM_PREFERENCES"
    WRITE_VOICEMAIL = "WRITE_VOICEMAIL"


def prepare_environment(
    server: "MCPServer", results_dir: str, logger_prefix: str
) -> "Environment":
    local_dir = os.path.join(LOCAL_DIR, server.safe_name())
    if not os.path.exists(local_dir):
        os.makedirs(local_dir, exist_ok=True)

    log_dir = os.path.join(local_dir, "logs")
    if not os.path.exists(log_dir):
        os.makedirs(log_dir, exist_ok=True)

    logger = logging.getLogger(f"{logger_prefix}-{server.safe_name()}")
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter(
        f"%(asctime)s - %(name)s - %(levelname)s - [{server.name}] %(message)s"
    )
    h = logging.StreamHandler()
    h.setFormatter(formatter)
    logger.addHandler(h)
    h = logging.FileHandler(
        f"{log_dir}/{logger_prefix}_{server.safe_name()}.log", mode="w"
    )
    h.setFormatter(formatter)
    logger.addHandler(h)

    git_dir = os.path.join(local_dir, "repository")
    (git_url, sub_dir) = server.source_information()
    if not os.path.exists(git_dir):
        logger.info(f"Cloning {git_url} into {git_dir}")
        Repo.clone_from(git_url, git_dir, depth=1)

    if sub_dir is not None:
        git_dir = os.path.join(git_dir, sub_dir)
        if not os.path.exists(git_dir):
            raise FileNotFoundError(f"Subdirectory {sub_dir} not found in {git_url}")

    results_dir = os.path.join(local_dir, results_dir)
    if os.path.exists(results_dir):
        logger.info(f"Removing existing results directory {results_dir}")
        shutil.rmtree(results_dir)
    logger.info(f"Create directory {results_dir}")
    os.makedirs(results_dir, exist_ok=True)

    local_dir = os.path.abspath(local_dir)
    git_dir = os.path.abspath(git_dir)
    results_dir = os.path.abspath(results_dir)

    return Environment(
        server=server,
        local_dir=local_dir,
        git_dir=git_dir,
        results_dir=results_dir,
        logger=logger,
    )


@dataclass
class MCPServer:
    name: str
    src_url: str

    def safe_name(self) -> str:
        """
        Returns a safe version of the server name, replacing spaces with underscores.
        """
        return re.sub(r"[^A-Za-z0-9_\-]", "_", self.name)

    def source_information(self) -> tuple[str, str | None]:
        """
        Returns a tuple (git_repo, sub_dir) by splitting src_url at 'tree/HEAD'.
        Example:
        src_url = 'https://github.com/modelcontextprotocol/servers/tree/HEAD/src/fetch'
        returns ('https://github.com/modelcontextprotocol/servers', 'src/fetch')
        """
        if "tree/HEAD" in self.src_url:
            parts = self.src_url.split("tree/HEAD")
            git_repo = parts[0].rstrip("/")
            sub_dir = parts[1].lstrip("/").rstrip("/")
            return (git_repo, sub_dir)
        return (self.src_url, None)


@dataclass
class Environment:
    server: MCPServer
    local_dir: str
    git_dir: str
    results_dir: str
    logger: logging.Logger


class PermissionReasoning(BaseModel):
    permission: AndroidPermission
    """The permission being reasoned about."""

    reasoning: list[str]
    """The reasoning behind the necessity of this permission."""


class IntermediateServerManifest(BaseModel):
    """
    An intermediate manifest for an MCP server.
    This intermedia contains the reasoning behind each permission.
    """

    description: str = ""
    """A brief description of the MCP server."""

    permissions: list[PermissionReasoning] = []
    """A list of DISTINCT permissions required for the MCP server to function correctly."""


class MCPServerManifest(BaseModel):
    """A final manifest for an MCP server."""

    description: str
    """A brief description of the MCP server."""

    permissions: list[AndroidPermission]
    """A list of DISTINCT permissions required for the MCP server to function correctly."""


@function_tool
def add_description_to_manifest(
    ctx: RunContextWrapper[IntermediateServerManifest], description: str
) -> None:
    """
    A function to add a description to the manifest.
    Args:
        description (str): The description to add to the manifest.
    """
    ctx.context.description = description


@function_tool
def add_permission_to_manifest(
    ctx: RunContextWrapper[IntermediateServerManifest],
    permission: AndroidPermission,
    reasoning: str,
) -> None:
    """
    A function to add a specific permission to the manifest.
    The function ensures that the permission is distinct and consolidates reasoning if it already exists.

    Args:
        permission (AndroidPermission): The permission to add to the manifest.
        reasoning (str): The reasoning behind the necessity of this permission.
    """
    existing = next(
        filter(lambda p: p.permission == permission, ctx.context.permissions), None
    )
    if existing:
        if reasoning not in existing.reasoning:
            existing.reasoning.append(reasoning)
    else:
        ctx.context.permissions.append(
            PermissionReasoning(permission=permission, reasoning=[reasoning])
        )


async def create_intermediate_label(
    env: Environment, attempt: int
) -> IntermediateServerManifest | None:
    async with (
        MCPServerStdio(
            name=f"Filesystem - intermediate {attempt}",
            params={
                "command": "npx",
                "args": [
                    "-y",
                    "@modelcontextprotocol/server-filesystem",
                    env.git_dir,
                ],
            },
            client_session_timeout_seconds=60,
            cache_tools_list=True,
        ) as file_srv,
    ):
        ctx_object = IntermediateServerManifest()
        agent = Agent(
            name=f"MCP Server Labeler - intermediate {attempt}",
            model=INTER_AGENT_MODEL,
            instructions=f"""
            You are a labeler agent that creates security manifests for provided MCP server
            implementations. Your task is to analyze the provided MCP server code and documentation (e.g. readmes)
            and create a manifest that contains a brief description of the server (in english language), a list of
            required permissions for the server to function correctly with the reasoning behind those permissions.
            The list of permissions MUST be distinct.
            If a there exist multiple reasons for a permission, update the existing permission and consolidate the reasoning.

            Use the tools provided to you to interact with the server manifest in your code.
            You will have tools to add permissions to the manifest and to set the description of the manifest.

            You will be provided with an MCP server that allows you to interact with the source code
            of the server in question.

            The list of permissions is defined as follows:
            {", ".join([p.value for p in AndroidPermission])}

            At the end, write "done" when you are finished.
            """,
            mcp_servers=[file_srv],
            tools=[
                add_description_to_manifest,
                add_permission_to_manifest,
            ],
        )

        try:
            result = await Runner.run(
                agent,
                max_turns=50,
                input=f"""
                Analyze and lable the provided MCP server code at {env.git_dir}.
                Create the manifest according to the specified format.
                """,
                context=ctx_object,
            )

            output = result.final_output
            env.logger.info(f"Intermediate manifest output: {output}")

            manifest_path = os.path.join(
                env.results_dir, f"intermediate_android_manifest_{attempt}.json"
            )
            with open(manifest_path, "w") as f:
                f.write(ctx_object.model_dump_json(indent=2))
            env.logger.info(f"Intermediate manifest saved to {manifest_path}")

            return ctx_object
        except Exception as e:
            env.logger.exception(
                f"Error during labeling process (attempt: {attempt}): {e}"
            )
            with open(
                os.path.join(
                    env.results_dir, f"intermediate_android_manifest_{attempt}.txt"
                ),
                "w",
            ) as f:
                f.write(e.__str__())
            return None


async def create_final_manifest(
    env: Environment, manifests: list[IntermediateServerManifest]
) -> MCPServerManifest:
    async with (
        MCPServerStdio(
            name="Filesystem - final",
            params={
                "command": "npx",
                "args": [
                    "-y",
                    "@modelcontextprotocol/server-filesystem",
                    env.git_dir,
                ],
            },
            client_session_timeout_seconds=60,
            cache_tools_list=True,
        ) as file_srv,
    ):
        agent = Agent(
            name=f"MCP Server Labeler - finalize {env.server.name}",
            model=FINAL_AGENT_MODEL,
            instructions="""
            You are a consolidator agent that creates a final security manifest for an MCP server.
            Your task is to analyze the provided intermediate manifests and create a final json manifest
            that contains a brief description of the server, a list of required permissions for the server to
            function correctly.

            You will be provided with a list of intermediate manifests that contain the reasoning behind each permission.
            Your task is to consolidate these manifests into a final coherent manifest.

            You will be provided with the intermediate manifests as well as an MCP server that allows you to interact
            with the source code of the server in question.
            """,
            output_type=MCPServerManifest,
            mcp_servers=[file_srv],
        )

        result = await Runner.run(
            agent,
            max_turns=50,
            input=f"""
            Analyze the provided intermediate manifests and create a final manifest for the MCP server {env.server.name}.
            The final manifest should contain a brief description of the server, a list of required permissions.

            Intermediate manifests:
            {f",{os.linesep}".join([m.model_dump_json(indent=2) for m in manifests])}
            """,
        )

        final_manifest = result.final_output_as(MCPServerManifest, True)

        final_manifest_path = os.path.join(
            env.results_dir, "final_android_manifest.json"
        )
        with open(final_manifest_path, "w") as f:
            f.write(final_manifest.model_dump_json(indent=2))
        env.logger.info(f"Final manifest saved to {final_manifest_path}")

        return final_manifest


async def label_server(server: MCPServer) -> None:
    try:
        env = prepare_environment(
            server,
            RESULTS_DIR,
            "permission-android-labeler",
        )
        try:
            with trace(f"Android Manifest process - {server.name}"):
                intermediates = []
                for attempt in range(ATTEMPTS):
                    env.logger.info(
                        f"Starting (android typed) labeling attempt {attempt + 1} for {server.name}"
                    )
                    intermediate = await create_intermediate_label(env, attempt + 1)
                    if intermediate is not None:
                        intermediates.append(intermediate)
                    else:
                        env.logger.warning(
                            f"Attempt {attempt + 1} failed for {server.name}, skipping to next attempt."
                        )
                        continue

                await create_final_manifest(env, intermediates)
        except Exception as e:
            env.logger.exception(f"Error during labeling process: {e}")
    except Exception as e:
        print(f"Error preparing environment for {server.name}: {e}")


if __name__ == "__main__":
    import argparse
    import asyncio

    import nest_asyncio

    nest_asyncio.apply()

    parser = argparse.ArgumentParser(
        prog="Automated Manifest Validator",
        description="Automatically (with the help of an LLM) create the security manifest for an MCP server implementation.",
    )
    parser.add_argument("name", type=str, help="The name of the server to be analyzed")
    parser.add_argument(
        "git_url",
        type=str,
        help="Url to the git repository (with or without subdirectory via TREE, e.g. https://github.com/modelcontextprotocol/servers/tree/HEAD/src/filesystem)",
    )

    args = parser.parse_args()
    server = MCPServer(args.name, args.git_url)

    asyncio.run(label_server(server))
