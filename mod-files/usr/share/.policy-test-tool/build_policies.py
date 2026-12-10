import json
import sys
import argparse

DEFAULTS = {
    "URLBlocklist": [],
    "EditBookmarksEnabled": True,
    "ChromeOsMultiProfileUserBehavior": "unrestricted",
    "DeveloperToolsAvailability": 1,
    "DefaultPopupsSetting": 1,
    "AllowDeletingBrowserHistory": True,
    "AllowDinosaurEasterEgg": True,
    "IncognitoModeAvailability": 0,
    "AllowScreenLock": True,
    "PasswordManagerEnabled": True,
    "TaskManagerEndProcessEnabled": True,
    "ForceGoogleSafeSearch": False,
    "ForceYouTubeRestrict": 0,
    "EasyUnlockAllowed": True,
    "DisableSafeBrowsingProceedAnyway": False,
    "DefaultCookiesSetting": 1,
    "VmManagementCliAllowed": True,
    "WifiSyncAndroidAllowed": True,
    "DeveloperToolsDisabled": False,
    "InstantTetheringAllowed": True,
    "NearbyShareAllowed": True,
    "PrintingEnabled": True,
    "SmartLockSigninAllowed": True,
    "PhoneHubAllowed": True,
    "DnsOverHttpsMode": "automatic",
    "BrowserLabsEnabled": True,
    "SafeSitesFilterBehavior": 0,
    "SafeBrowsingProtectionLevel": 0,
    "DownloadRestrictions": 0,
    "NetworkPredictionOptions": 0,
    "ArcEnabled": True,
    "ArcPolicy": "{\"applications\":[],\"playStoreMode\":\"BLACKLIST\"}",
    "UserBorealisAllowed": True,
    "VpnConfigAllowed": True,
    "CrostiniAllowed": True,
    "SystemTerminalSshAllowed": True,
    "FastPairEnabled": True,
}

PASSTHROUGH_POLICIES = [
    "ManagedBookmarks",
    "OpenNetworkConfiguration",
    "WebAppInstallForceList",
    "Printers",
    "PrintersBulkConfiguration",
    "PrintersBulkAccessMode",
    "PrintersBulkBlocklist",
    "PrintersBulkAllowlist",
    "UserPrintersAllowed",
    "ScreenCaptureAllowed",
    "ScreenCaptureAllowedByOrigins",
    "TabCaptureAllowedByOrigins",
    "WindowCaptureAllowedByOrigins",
    "SameOriginTabCaptureAllowedByOrigins",
    "DesktopCaptureAllowedByOrigins",
    "AutoSelectCertificateForUrls",
    "CACertificates",
    "CACertificatesWithConstraints",
    "RequiredClientCertificateForUser",
]


def _value_of(entry):
    if isinstance(entry, dict) and "value" in entry:
        return entry["value"]
    return entry


def _policy_containers(policy_source):
    pv = policy_source.get("policyValues") if isinstance(policy_source, dict) else None
    pv_chrome = pv.get("chrome") if isinstance(pv, dict) else None
    candidates = [
        ("chrome", policy_source.get("chrome")),
        ("chromePolicies", policy_source.get("chromePolicies")),
        ("policyValues.chrome.policies", (pv_chrome or {}).get("policies") if isinstance(pv_chrome, dict) else None),
        ("policyValues.chrome", pv_chrome),
        ("<root>", policy_source),
    ]
    for label, d in candidates:
        if isinstance(d, dict):
            yield label, d


def find_policy(policy_source, key):
    """Return (value, container_label) for key, or (None, None) if it is nowhere."""
    for label, d in _policy_containers(policy_source):
        if key in d:
            return _value_of(d[key]), label
    return None, None


def build_ext_settings(forcelist, install_ublock, force_exts):
    ext_settings = {}
    for entry in forcelist:
        if ";" in entry:
            ext_id, update_url = entry.split(";", 1)
        else:
            ext_id = entry
            update_url = "https://clients2.google.com/service/update2/crx"
        entry_dict = ext_settings.get(ext_id, {})
        if ext_id in force_exts:
            entry_dict["installation_mode"] = "force_installed"
        else:
            entry_dict["installation_mode"] = "normal_installed"
        entry_dict["update_url"] = update_url
        ext_settings[ext_id] = entry_dict

    if install_ublock:
        ext_settings["blockddmmcjpfkbhanlgegpmjpfpfjka"] = {
            "installation_mode": "normal_installed",
            "update_url": "https://ublock.r58playz.dev/update.xml",
        }

    return ext_settings

def ext_list(s):
    if not s or not str(s).strip():
        return []
    return [i.strip() for i in str(s).split(",") if i.strip()]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--extracted", required=True, help="Path to extracted.json")
    parser.add_argument("--policy-source", required=True, help="Path to original policy.json (for passthrough fields)")
    parser.add_argument("--email", required=True, help="Target user email")
    parser.add_argument("--ublock", action="store_true", help="Install uBlock Origin")
    parser.add_argument("--force-install-exts", type=ext_list, nargs="?", const="", default=[], help="IDs to keep on force install separated by commas")
    parser.add_argument("--output", required=True, help="Output policies.json path")
    args = parser.parse_args()

    with open(args.extracted, "r", encoding="utf-8") as f:
        extracted = json.load(f)

    with open(args.policy_source, "r", encoding="utf-8") as f:
        policy_source = json.load(f)

    user = dict(DEFAULTS)

    found, missing = [], []
    for key in PASSTHROUGH_POLICIES:
        val, label = find_policy(policy_source, key)
        if val is not None:
            user[key] = val
            found.append(f"{key} (from {label})")
        else:
            missing.append(key)
    print("passthrough found:   " + (", ".join(found) if found else "(none)"), file=sys.stderr)
    print("passthrough missing: " + (", ".join(missing) if missing else "(none)"), file=sys.stderr)
    if not found:
        containers = [label for label, _ in _policy_containers(policy_source)]
        print("WARNING: no passthrough policies matched. Top-level keys in policy.json: "
              + ", ".join(sorted(policy_source.keys()) if isinstance(policy_source, dict) else ["<not an object>"]),
              file=sys.stderr)
        print("         containers searched: " + ", ".join(containers), file=sys.stderr)

    forcelist = extracted.get("user", {}).get("ExtensionInstallForcelist", [])
    if isinstance(forcelist, list) and forcelist:
        user["ExtensionInstallForcelist"] = forcelist

    if args.ublock:
        existing = user.get("ExtensionInstallForcelist", [])
        ublock_entry = "blockddmmcjpfkbhanlgegpmjpfpfjka;https://ublock.r58playz.dev/update.xml"
        if ublock_entry not in existing:
            existing.append(ublock_entry)
        user["ExtensionInstallForcelist"] = existing

    user["ExtensionSettings"] = build_ext_settings(
        user.get("ExtensionInstallForcelist", []),
        args.ublock,
        args.force_install_exts,
    )

    result = {
        "policy_user": args.email,
        "managed_users": ["*"],
        "use_universal_signing_keys": True,
        "user": user,
        "extensions": extracted.get("extensions", {}),
        "device": {},
    }

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)

    print(f"policies.json written to {args.output}")

if __name__ == "__main__":
    main()
