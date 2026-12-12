# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.6.0](https://github.com/water-rs/browsers/compare/wpe-v0.5.1...wpe-v0.6.0) - 2026-12-12

### Added

- [**breaking**] upgrade wgpu to 31.0.1

### Fixed

- *(wpe)* replace remaining suiteki::Str import in runtime_smoke example
- *(wpe)* derive WPE_WEBKIT_VERSION from runtime/source.toml
- *(wpe)* enable waterui-graphics/image-decode for runtime-smoke
- *(wpe)* enable waterui-graphics/image-decode for runtime-smoke example

### Other

- *(release)* prepare 0.6.0 against waterui 0.6.0
- allow waterui 0.6.x in dependency version requirements
- *(deps)* point waterui dependencies back to main
- *(deps)* use waterui_core::Str and crates.io wgpu-external-frame 0.4.1
- bump nami to 0.14 and drop [patch.crates-io] git overrides
- pin multi-arch wpe-build digest with Mesa 25.0.7 Lavapipe
- install backports Mesa Vulkan driver in wpe-build for SHADER_F16
- match system graphics libraries by SONAME when packaging
- *(wpe)* trust workspace directory and bootstrap rustup inside container
- migrate browser CI to Nix and WPE runtime jobs to pinned Debian image
- Merge branch 'main' into fix/117-wpe-webkit-2.54.3
- *(input)* extract and cover CEF and WPE scroll delta sign negation
- *(wpe)* update WPE WebKit pin to 2.54.3
- point browser-cef/wpe waterui-accessibility back to main
- Merge remote-tracking branch 'origin/main' into refactor/4770-slim-core-ui
- *(engines)* implement typed WebViewController and accept OpenedWebView in webview realizations
- *(deps)* depend on waterui-accessibility
- use imported WebViewController
- expose WebView realization to backends without environment hooks
- follow the framework's typed-hooks head
- [**breaking**] browser engines realize WebView through hook types
- release from main and retire dev ([#104](https://github.com/water-rs/browsers/pull/104))
- sync main with dev before single-trunk cutover
- setup standalone workspace files, CI workflows, and release-plz
