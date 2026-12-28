# Do-not-touch rules: numbered sources

Source list for the Linux and macOS do-not-touch rules shipped in `config/computer-scope-defaults-linux-macos.json`.
Each rule cites these numbers in its `sources` field. Where a page supports the operation but not the
consequence, the rule stays conservative: the default is to block.

## Sources

- [S1] least privilege - Glossary. https://csrc.nist.gov/Glossary/term/least_privilege  (primary)
- [S2] StopRansomware Guide. https://www.cisa.gov/stopransomware/ransomware-guide  (primary)
- [S3] Impact T1490: Inhibit System Recovery. https://attack.mitre.org/techniques/T1490/  (primary)
- [S4] Filesystem Hierarchy Standard 3.0. https://refspecs.linuxfoundation.org/FHS_3.0/fhs.html  (primary)
- [S5] systemd.unit. https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html  (primary)
- [S6] initrd - Linux kernel documentation. https://docs.kernel.org/admin-guide/initrd.html  (primary)
- [S7] GNU GRUB Manual - Configuration. https://www.gnu.org/software/grub/manual/grub/html_node/Configuration.html  (primary)
- [S8] Boot Loader Specification. https://uapi-group.org/specifications/specs/boot_loader_specification  (primary)
- [S9] passwd(5) - Linux manual page. https://man7.org/linux/man-pages/man5/passwd.5.html  (primary)
- [S10] GnuPG Configuration. https://www.gnupg.org/documentation/manuals/gnupg/GPG-Configuration.html  (primary)
- [S11] XDG Base Directory Specification. https://specifications.freedesktop.org/basedir/latest  (primary)
- [S12] wipefs(8). https://manpages.debian.org/testing/util-linux/wipefs.8.en.html  (primary)
- [S13] mdadm(8) - Linux manual page. https://man7.org/linux/man-pages/man8/mdadm.8.html  (primary)
- [S14] dpkg(1). https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html  (primary)
- [S15] Docker daemon configuration. https://docs.docker.com/engine/daemon  (primary)
- [S16] auditd(8). https://manpages.debian.org/testing/auditd/auditd.8.en.html  (primary)
- [S17] System logging. https://www.ubuntu.com/os/docs/latest/how-to/system-management/system-services/system-logging  (primary)
- [S18] Treating / specially. https://www.gnu.org/software/coreutils/manual/html_node/Treating-_002f-specially.html  (primary)
- [S19] chattr(1). https://man7.org/linux/man-pages/man1/chattr.1.html  (primary)
- [S20] crontab(5). https://man7.org/linux/man-pages/man5/crontab.5.html  (primary)
- [S21] hosts(5). https://man7.org/linux/man-pages/man5/hosts.5.html  (primary)
- [S22] Storage udev device naming rules. https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10/storage-udev_device_naming_rules  (primary)
- [S23] System Integrity Protection. https://support.apple.com/guide/platform-support/system-integrity-protection-sup898b4a0db/web  (primary)
- [S24] Role of Apple File System. https://support.apple.com/guide/security/role-of-apple-file-system-seca6147599e/web  (primary)
- [S25] Recovery mode on Mac. https://support.apple.com/en-us/102518  (primary)
- [S26] Script management with launchd. https://support.apple.com/guide/terminal/script-management-with-launchd-apdc6c1077b-5d5d-4d35-9c19-60f2397b2369/mac  (primary)
- [S27] Add, delete, or erase APFS volumes. https://support.apple.com/guide/disk-utility/add-delete-or-erase-apfs-volumes-dskua9e6a110/mac  (primary)
- [S28] Time Machine backups. https://support.apple.com/en-us/102154  (primary)
- [S29] Manage FileVault. https://support.apple.com/guide/platform-support/manage-filevault-supe5b6bc3d2/web  (primary)
- [S30] Firewall security in macOS. https://support.apple.com/guide/security/firewall-security-in-macos-seca0e83763f/web  (primary)
- [S31] Gatekeeper and runtime protection. https://support.apple.com/guide/security/gatekeeper-and-runtime-protection-sec5599b66df/web  (primary)
- [S32] Protecting against malware. https://support.apple.com/guide/security/protecting-against-malware-sec469d47bd8/web  (primary)
- [S33] New macOS vulnerability Powerdir could lead to unauthorized user data access. https://www.microsoft.com/en-us/security/blog/2022/01/10/new-macos-vulnerability-powerdir-could-lead-to-unauthorized-user-data-access  (secondary)
- [S34] Upcoming notarization requirements. https://developer.apple.com/support/upcoming-requirements/requirement-20250218a  (primary)
- [S35] Copy keychains. https://support.apple.com/guide/keychain-access/copy-keychains-kyca1121/mac  (primary)
- [S36] What you can do with iCloud and Messages. https://support.apple.com/guide/icloud/what-you-can-do-with-icloud-and-messages-mma17ed475f7/icloud  (primary)
- [S37] Share files with others who use your Mac. https://support.apple.com/guide/mac-help/share-files-with-others-who-use-your-mac-mchlp1122/mac  (primary)
- [S38] macOS Library directories. https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/FileSystemProgrammingGuide/MacOSXDirectories/MacOSXDirectories.html  (primary)
- [S39] Security Overview - Architecture. https://developer.apple.com/library/archive/documentation/Security/Conceptual/Security_Overview/Architecture/Architecture.html  (primary)
- [S40] Schedule your Mac to turn on or off. https://support.apple.com/guide/mac-help/schedule-your-mac-to-turn-on-or-off-mchl40376151/mac  (primary)
- [S41] Homebrew FAQ. https://docs.brew.sh/FAQ  (primary)
- [S42] File System Overview. https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/FileSystemProgrammingGuide/FileSystemOverview/FileSystemOverview.html  (primary)
- [S43] networksetup(8). https://keith.github.io/xcode-man-pages/networksetup.8.html  (secondary)
- [S44] xcode-select(1). https://keith.github.io/xcode-man-pages/xcode-select.1.html  (secondary)
- [S45] ld.so(8). https://man7.org/linux/man-pages/man8/ld.so.8.html  (primary)

## Weak spots to keep honest

- S13 (mdadm), S24 (APFS), S27 (disk utility) and S41 (Homebrew) support the named operations. They do
  not settle version-specific repair, balance or snapshot behaviour, so every delete, destroy, shrink and
  repair rule stays blocked rather than trying to judge safety.
- S43, S44 and S33 are secondary pages. The rules that cite them stay conservative.
- Distro coverage is Debian/Ubuntu, Fedora/RHEL, Arch and openSUSE. NixOS and read-only image systems are
  not covered by these paths and need their own rules before the app claims support there.
- OpenRC, runit, SysV init and s6 behaviour is not established by the systemd pages. Those systems need
  their own service rules.
