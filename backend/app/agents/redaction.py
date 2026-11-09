import re


class Redactor:
    def __init__(self, secrets=()):
        self.secrets = [secret for secret in secrets if secret]

    def text(self, value: str) -> str:
        for secret in self.secrets:
            value = value.replace(secret, "[REDACTED]")
        value = re.sub(
            r"-----BEGIN [^-]*PRIVATE KEY-----.*?-----END [^-]*PRIVATE KEY-----",
            "[REDACTED PRIVATE KEY]",
            value,
            flags=re.DOTALL,
        )
        value = re.sub(r"\bAKIA[0-9A-Z]{16}\b", "[REDACTED]", value)
        value = re.sub(r"(?i)(bearer\s+)[A-Za-z0-9._~+/-]+", r"\1[REDACTED]", value)
        value = re.sub(
            r"(?i)((?:api[_-]?key|password|passwd|secret|access[_-]?token|authorization)"
            r"[\"']?\s*[:=]\s*)([\"'])(.*?)\2",
            r"\1[REDACTED]",
            value,
        )
        value = re.sub(r"\bAIza[0-9A-Za-z_-]{20,}\b|\bsk-[0-9A-Za-z_-]{20,}\b", "[REDACTED]", value)
        value = re.sub(
            r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b", "[REDACTED]", value
        )
        value = re.sub(
            r"(?i)((?:api[_-]?key|password|passwd|secret|access[_-]?token|authorization)"
            r"[\"']?\s*[:=]\s*[\"']?)[^\s,;\"'}]+",
            r"\1[REDACTED]",
            value,
        )
        value = re.sub(r"(https?://)[^\s/@:]+:[^\s/@]+@", r"\1[REDACTED]@", value)
        return value

    def clean(self, value):
        if isinstance(value, str):
            return self.text(value)
        if isinstance(value, dict):
            return {
                str(key): "[REDACTED]"
                if re.search(r"(?i)password|secret|token|api.?key|authorization", str(key))
                else self.clean(item)
                for key, item in value.items()
            }
        if isinstance(value, (list, tuple)):
            return [self.clean(item) for item in value]
        return value
