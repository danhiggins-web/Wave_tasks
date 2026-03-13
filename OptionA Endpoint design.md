# Part 1 - Endpoint Design Scenario

## Scope and Assumptions

- Fleet size: 1,000 users globally across Windows, macOS and ChromeOS
- Management stack: MDM platform with identity provider integration and conditional access.
- Identity source: centralized cloud IdP (for example Entra ID/Okta), SSO + MFA enforced.
- Device ownership: corporate-owned by default, with limited BYOD support.

## Endpoint Topology

See PDF

## Device Enrollment Approach

### Enrollment model by platform

- Windows: Autopilot-style enrollment (user-driven for knowledge workers, pre-provisioned for frontline/high-volume deployments).
- macOS: Apple Automated Device Enrollment (ADE) with MDM profile assignment by department/risk level.
- ChromeOS: Zero-touch enrollment with organizational unit mapping and forced enrollment.

### User-driven vs pre-provisioned

- User-driven to reduce IT handling overheads.
- Pre-provisioned Ability to deploy custom or role based builds to endusers e.g. Security staff / event staff builds.
- Decision logic: role criticality, data sensitivity, onboarding SLA, and support model.

## Identity Assumptions

- All users authenticate through a single cloud IdP tenant.
- MFA required for all interactive sign-ins.
- Conditional access gates SaaS access based on:
  - compliant device,
  - known user risk,
  - approved geographic/network posture.
- Local admin rights are removed by default; just-in-time privilege elevation process is used.

## Security Baseline (Day One Controls)

### Core controls to enforce immediately

- Full disk encryption:
  - Windows: BitLocker (recovery keys to MDM).
  - macOS: FileVault, with backed-up recovery keys to MDM
  - ChromeOS: verify hardware-backed encryption state.
- Endpoint protection and EDR agent deployed and tamper-protected.
- Host firewall enabled with centrally managed policy.
- Minimum OS version and patch level compliance checks.
- Strong authentication:
  - password policy or passwordless standard,
  - MFA for all users.
- USB/removable media restrictions based on policy tier.
- Browser hardening baseline (Chrome enterprise policies, extension allowlist, safe browsing controls).

## Application Management Strategy

### Deploy, update, remove

- Packaging:
  - Windows: MSI packages via MDM + winget-backed repair where appropriate.
  - macOS: signed PKG/DMG and managed app assignments.
  - ChromeOS: managed Play Store/Chrome Web Store allowlist.
- Ring-based deployment:
  - Pilot test ring (IT + selected power users),
  - Early adopter ring,
  - Broad production ring.
- Update policy:
  - Auto-update enabled for browsers/security tools.
  - Controlled deferral for major OS features to reduce business disruption.
- Removal/decommissioning:
  - Remove unapproved apps through compliance policy and uninstall actions.
  - Remote wipe/retire workflows for lost, stolen, or offboarded devices.

## Update and Compliance Strategy

### OS update governance

- Establish minimum supported versions per platform.
- Monthly patch cadence for quality/security updates.
- Expedited out-of-band rollout path for critical CVEs.
- Rollback and pause controls for failed updates.

### Compliance reporting

- Device compliance dashboard by OS, region, and business unit.

- Core Metrics:
  - encryption status,
  - EDR presence/health,
  - patch age,
  - policy drift,
  - stale device inventory.

- Non-compliant endpoints trigger:
  1. User notification,
  2. Ticket creation for IT,
  3. Conditional access restrictions if unresolved.

## Operating Model Notes

- Documentation and runbooks are centralised and version-controlled.
- All remediation events are auditable (ticketing API + device timeline).
- Exceptions process is time-bound and approved by IT Security.
