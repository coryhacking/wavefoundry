# 26hz0-adr — Remove Windows wave work by handle

Owner: Engineering
Status: accepted
Last verified: 2026-12-19

## Context

Windows lacks the POSIX descriptor operations used to remove disposable work. Resolving a checked path again can redirect deletion through a replacement junction.

## Decision

Use `ctypes` with startup API and ABI checks. Pin directories without delete sharing, verify volume and file identity, and open each child relative to its parent handle without following reparse points. Delete by handle. Protect the owner from writes and replacement and recheck authority before every deletion. Close requires the current generation. Explicit cleanup requires the current preview token and eligible record state, including for an absent owner.

## Consequences

Owned work can be reclaimed on Windows without a new dependency. Refuse on missing proof and stop on sharing violations. Partial failure can leave work behind. Close restores the owner after failed final directory removal or reports restoration failure. POSIX cleanup stays unchanged. Receipt snapshots remain POSIX-only.

Windows Server 2025 build 26100 with CPython 3.12.10 passed the native cleanup tests.

## Alternatives Considered

| Alternative | Reason rejected |
|-------------|----------------|
| Check paths before recursive deletion | A parent can change between check and use. |
| Retain all work | Operators must remove closed waves’ scratch by hand. |

## References

- [Windows work cleanup specification](../../waves/26j02%20native-windows-work-folder-cleanup/25lsf-enh%20native-windows-work-folder-removal.md)
- [Native qualification](../../references/native-windows-support.md#wave-work-cleanup)
