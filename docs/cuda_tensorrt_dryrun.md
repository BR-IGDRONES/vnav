# CUDA and TensorRT: dry-run and compatibility (27 Nov 2026)

Status: **dry-run only. Nothing installed, nothing changed.** Waiting for the operator's decisions in §5.

Labels: VERIFIED = read on this Jetson (dpkg, apt-get -s). SEARCH = taken from a web search result summary; the primary NVIDIA page was not opened (PARTIAL).

## 1. What is installed (VERIFIED, dpkg, 27 Nov 2026)

The Knowledge Base (§3) and `docs/status.md` say CUDA and TensorRT are **not installed**. That is wrong. The packages are present:

| Package | Installed version | Installed (dpkg log / directory date) |
|---|---|---|
| `nvidia-jetpack` | 7.2.1-b49 | 2026-11-19 17:14 |
| `nvidia-tensorrt-dev` | 7.2.1-b49 | 2026-11-19 17:14 |
| `cuda-toolkit-13-2`, `cuda-compiler-13-2`, `cuda-libraries-13-2` | 13.2.2-1 | `/usr/local/cuda-13.2` dated 2026-11-17 |
| `libcudnn9-cuda-13`, `libcudnn9-dev-cuda-13` | 9.20.0.46-1 | — |
| `libnvinfer-dev`, `libnvinfer-bin`, `libnvinfer-plugin-dev` and related | 10.16.2.10-1+cuda13.2 | — |
| `/usr/local/cuda` | symlink to `/etc/alternatives/cuda` (created 2026-11-19) | — |

Who installed these, and when, is not recorded in this project. The earliest `nvidia-jetpack` install line is 19 Nov 2026, before the project's Phase 1 KB date (26 Nov). **Operator to confirm**: whether this was part of the JetPack install (the NVIDIA ISO path). The configuration lock (KB §4.2) only covers `nvidia-l4t-*` and the Arducam kernel package, and those are still held (68 packages, unchanged).

## 2. MoP dry-run checks (VERIFIED, `apt-get -s`, read-only)

Package list checked: `cuda-toolkit-13-2 libnvinfer-dev libnvinfer-bin libcudnn9-dev-cuda-13 nvidia-jetpack`.

- **Check 1** (what would be installed or removed): lists 20 `Inst` lines. These are all **upgrades** of already-installed packages to 7.2.2-b56 (JetPack meta-packages, `nvidia-cuda`, `nvidia-cudnn`, `nvidia-vpi` 4.1.4 → 4.1.6, `libnvinfer11` 11.4.1.31 with cuda13.4). No `Remv` lines.
- **Check 2** (removals, upgrades, nvidia-l4t, arducam, linux packages): **not empty**. It lists upgrades of `nvidia-jetpack`, `nvidia-tensorrt`, `tensorrt` (10.16.2 → 11.4.1), `nvidia-nsight-systems`, `nvidia-cupva`, `nvidia-container` and the TensorRT dev packages. No `nvidia-l4t` or `arducam` or `linux-` upgrades are listed (those are held).

Result: **the MoP check 2 fails** for these packages. Per the MoP, the failing set must not be installed. Nothing has been installed.

**Risk found:** the NVIDIA apt source (`L4T Jetson:stable`) offers 7.2.2 candidates. The configuration lock holds `nvidia-l4t-*` and the Arducam kernel package, but **not** `nvidia-jetpack`, `tensorrt`, the CUDA packages or the cuDNN packages. A plain `apt upgrade` would upgrade them (the lock rules forbid `apt upgrade` anyway, but the hold list does not protect against an accidental run). Holding them needs approval (§5).

## 3. Compatibility with JetPack 7.2.1 (SEARCH, PARTIAL)

From the NVIDIA JetPack archive page for 7.2.1 (search-result summary; primary page not opened):
- CUDA **13.2.2**, cuDNN **9.20.0**, TensorRT **10.16.2** (matches the installed versions in §1).
- Base OS Ubuntu 24.04, kernel 6.8 (matches this board).

Sources (search results):
- [JetPack SDK Downloads and Notes Archive JP 7.2.1](https://developer.nvidia.com/embedded/jetpack/downloads/archive-7.2.1)
- [Where is TensorRT on Jetson Orin Nano in JetPack 7.2.1? (NVIDIA forums)](https://forums.developer.nvidia.com/t/where-is-tensorrt-on-jetson-orin-nano-in-jetpack-7-2-1/384616)
- [Jetpack 7.2.2 and tensorrt (NVIDIA forums)](https://forums.developer.nvidia.com/t/jetpack-7-2-2-and-tensorrt/389725)

Forum reports (unverified here): TensorRT on the Orin Nano may not be visible after the ISO install; NVIDIA staff suggest `sudo apt install nvidia-tensorrt nvidia-tensorrt-dev`. Here `nvidia-tensorrt-dev` is already installed.

**Implication:** the installed CUDA/TensorRT/cuDNN set matches JetPack 7.2.1 as far as the search result shows. The 7.2.2 candidate changes TensorRT to 11.4.1 and CUDA to 13.4: TensorRT engines built on 7.2.1 would need rebuilding, and it is a JetPack version change (forbidden without approval).

## 4. What this means for Phase 10

- The GPU stack needed for the matcher (TensorRT) is already present at the version matching the BSP. No install is needed for a first test.
- The KB and status are out of date on this point (§1).
- Any TensorRT engine must be built on this Jetson and tied to TensorRT 10.16.2 (MoP 10.2).

## 5. Decisions needed from the operator (nothing done)

1. **KB correction:** CUDA 13.2.2, cuDNN 9.20.0 and TensorRT 10.16.2 are installed (§1). Approve a KB entry (verified facts only) and confirm how they were installed.
2. **Hold the GPU and JetPack packages** (`nvidia-jetpack`, `nvidia-tensorrt`, `tensorrt`, `libnvinfer*`, `cuda-*-13-2`, `libcudnn9*`) so that a JetPack 7.2.2 upgrade cannot happen by accident. This is a configuration change: `sudo apt-mark hold ...`. Not done.
3. **Check the Jetson's NVIDIA apt source** before any future upgrade (the candidate versions in §2 are the 7.2.2 set).

No package is to be installed or upgraded for this item. Nothing in this document changes the configuration lock.
