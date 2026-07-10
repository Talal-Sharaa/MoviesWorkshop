# Security policy

## Supported versions

Security fixes are provided for the latest published release.

## Reporting a vulnerability

Use GitHub's private vulnerability reporting feature for this repository. Include the affected version, operating system, reproduction steps, potential impact, and any proposed mitigation. Do not include private media or subtitle content.

Please allow reasonable time to investigate before public disclosure. Confirmed issues will be acknowledged, fixed on a private branch when appropriate, and credited with the reporter's permission.

## Scope

Security-sensitive areas include:

- path and FFmpeg filter injection;
- unsafe archive or dependency installation behavior;
- unexpected network transmission;
- command execution beyond the displayed package-manager operation;
- arbitrary file overwrite or deletion;
- malicious subtitle or font handling that MoviesWorkshop can reasonably mitigate.

FFmpeg and operating-system package-manager vulnerabilities should also be reported to their upstream maintainers.
