"""Expert system for Topic 20 — plain IF-THEN rules, no machine learning.

Run it on its own:  python expert_system.py
It prints the result for 4 demo logs, so you can see it working
before any model training.
"""

# Each rule returns: (incident_type, severity, action, explanation)


def classify_by_rules(log):
    """log is a dict with these keys (all numbers unless noted):
    duration, src_bytes, dst_bytes, num_failed_logins, logged_in (0/1),
    root_shell (0/1), count, srv_count, serror_rate, diff_srv_rate.
    Missing keys default to 0.
    """
    failed = log.get("num_failed_logins", 0)
    root = log.get("root_shell", 0)
    count = log.get("count", 0)
    serror = log.get("serror_rate", 0.0)
    diff_srv = log.get("diff_srv_rate", 0.0)
    srv_count = log.get("srv_count", 0)
    logged_in = log.get("logged_in", 0)

    # Rule 2 first: root access is the most dangerous, check it first.
    if root == 1:
        return ("U2R — Privilege Escalation", "Critical",
                "Isolate the machine and check what the attacker changed.",
                "Root shell was gained, so an attacker now has admin power.")

    # Rule 1: many failed logins = someone guessing passwords.
    if failed >= 10:
        return ("R2L — Brute Force login attack", "High",
                "Block the source IP and force a password reset.",
                f"{failed} failed logins — far above normal, so this looks "
                "like password guessing, not a person mistyping.")

    # Rule 3: flood of connections, most failing = denial of service.
    if count >= 100 and serror > 0.5:
        return ("DoS — Denial of Service flood", "Critical",
                "Block the source IP and rate-limit new connections.",
                f"{count} connections in a short time with {serror:.0%} of "
                "them failing — the service is being flooded.")

    # Rule 4: one machine touching many different services = scanning.
    if srv_count >= 20 and diff_srv > 0.5:
        return ("Probe — Port / service scanning", "Medium",
                "Keep watching this IP and block it if scanning continues.",
                "One machine probed many different services, which is how "
                "an attacker maps a network before attacking.")

    # Rule 5: logged in from outside after failed attempts.
    if logged_in == 1 and failed >= 3:
        return ("R2L — Suspicious remote login", "High",
                "Disable the account until the owner confirms it was them.",
                "Login succeeded only after several failed attempts, so "
                "the password may have been guessed.")

    # Rule 6: nothing suspicious found.
    return ("Normal", "Low",
            "No action — just keep the log for records.",
            "No rule matched: normal traffic, no failed logins, no flood, "
            "no scanning, no root access.")


DEMO_LOGS = {
    "Normal office user": {"duration": 0, "src_bytes": 491, "dst_bytes": 0,
                           "num_failed_logins": 0, "logged_in": 1,
                           "root_shell": 0, "count": 2, "srv_count": 2,
                           "serror_rate": 0.0, "diff_srv_rate": 0.0},
    "Brute force attack": {"duration": 0, "src_bytes": 0, "dst_bytes": 0,
                           "num_failed_logins": 12, "logged_in": 0,
                           "root_shell": 0, "count": 5, "srv_count": 5,
                           "serror_rate": 0.0, "diff_srv_rate": 0.0},
    "DoS flood": {"duration": 0, "src_bytes": 0, "dst_bytes": 0,
                  "num_failed_logins": 0, "logged_in": 0,
                  "root_shell": 0, "count": 250, "srv_count": 250,
                  "serror_rate": 0.9, "diff_srv_rate": 0.0},
    "Port scan": {"duration": 0, "src_bytes": 0, "dst_bytes": 0,
                  "num_failed_logins": 0, "logged_in": 0,
                  "root_shell": 0, "count": 30, "srv_count": 30,
                  "serror_rate": 0.0, "diff_srv_rate": 0.8},
}


if __name__ == "__main__":
    for name, log in DEMO_LOGS.items():
        incident, severity, action, why = classify_by_rules(log)
        print(f"{name}: {incident} | Severity: {severity}")
        print(f"  Why: {why}")
        print(f"  Action: {action}\n")
