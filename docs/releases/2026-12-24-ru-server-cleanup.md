# RU server cleanup — 24 December 2026

Owner request: remove everything old that belongs to the VPN from the RU server, and MicroTrader. Done 24 December:
disk use 84% to 59%, free space 4.6GB to 12GB.

## Removed

- 47 old public downloads: Android beta13 to beta125, Windows 0.2.9 to 0.2.13 and 0.2.15, four Linux previews and
  their texts. Their links now answer 404; the nginx routes were left in place and nginx was not reloaded.
- 27 byte-identical copies of downloads in old stage and publication directories. Their journals and saved
  configurations stay.
- Two stopped build containers, the builder, phase0 and old WireGuard images, the Rust base image, the build cache.
- MicroTrader: 13 containers, its images, network, database volume (no tables) and `/opt/apps/microtrader`.

## Kept

- Android beta126, beta129 and beta132, Windows 0.2.14, 0.2.16 and 0.2.17, Linux 0.2.11, and the audio codec sources of
  every published Android version (licence).
- **Never remove the APK of a version that is in use from beta132 on:** the application checks its connection with
  its own APK (`DataHealth.java`).
- Databases, keys, profiles, recovery and rollback records, running services, the `certbot` image and `zololenta`.
- By owner decision the sites stay for good: `zololenta` and `family_connect-site`. The stopped RU AWG and TCP services
  are not started either: these modes are blocked in Russia.

## Copy and restore

The 47 files and MicroTrader (directory with 7 commits that are not on GitHub, database dump, container settings)
were copied to the owner laptop first, `/mnt/data/family-connect-work/ru-server-archive-20261224`, and checked by
SHA256. The MicroTrader archive contains its `.env`: keep it private. To restore a download, copy the file back into
`state-product-https/config/downloads`; its route still exists. Images are rebuilt from source.

## Checks

Other containers unchanged; `scripts/verify_public_invitation.py` PASS; kept downloads answer 200. No VPN connection
was tested. The system journal (2.7GB) was not touched.
