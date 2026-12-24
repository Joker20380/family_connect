# Third-party components / Сторонние компоненты

Family Connect includes WireGuard's embeddable tunnel service (wireguard-windows v1.0.1, tag object a4b7f47672b393698127ca14a58f5953bc8b5217) and the official WireGuardNT 1.1 SDK binary. Their original notices are distributed in this directory. WireGuard is a registered trademark of Jason A. Donenfeld. Family Connect is an independent product.

Family Connect включает встраиваемую службу WireGuard и официальный бинарный компонент WireGuardNT. Оригинальные лицензии поставляются в этом каталоге. Family Connect — независимый продукт.

.NET runtime: Microsoft and contributors, MIT; https://github.com/dotnet/runtime/blob/main/LICENSE.TXT . Bundled runtime files retain their signatures and notices.

BouncyCastle.Cryptography 2.7.0: The Legion of the Bouncy Castle, MIT; https://github.com/bcgit/bc-csharp/blob/master/LICENSE.md . The build copies the NuGet package's license into this directory.

Dependency source / исходники зависимостей:
- https://git.zx2c4.com/wireguard-windows/
- https://git.zx2c4.com/wireguard-nt/
- https://github.com/bcgit/bc-csharp/
- https://github.com/dotnet/runtime/

TCP preview includes pinned Xray-core (MPL-2.0) and official Wintun 0.14.1. Original license texts and build hashes are installed under `tcp/licenses` and `tcp/build.json`. Xray source revision: d2758a023cd7f4174a5a5fa4ff66e487d4342ba0, https://github.com/XTLS/Xray-core . Wintun: https://www.wintun.net/ .

AWG preview includes amneziawg-go 3.1 revision b5928efb6ca19f0153958460c3d141f04abc5c2e with the local TUN startup patch (MIT), https://github.com/amnezia-vpn/amneziawg-go ; original license and Wintun notice are installed under `awg/licenses`. The CI peer fixture is excluded from the installer.

MESH includes the service-owned worker `fc-mesh.exe`, built from this repository's accepted native sources (`packaging/windows/native-reference.json`) with the same pinned Xray-core revision and the packet-boundary modification distributed as `mesh/licenses/Xray-modifications.patch` (MPL-2.0), the Go standard library and the Go modules listed in `mesh/dependencies.json`. Their original notices are installed under `mesh/licenses`; `mesh/build.json` records the source digest and the SHA-256 of the worker, and the application starts only that file. It uses the same official Wintun 0.14.1. A build made without the worker has no `mesh` folder and no MESH mode.
