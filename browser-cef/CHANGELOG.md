# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.6.0](https://github.com/water-rs/browsers/compare/cef-v0.5.1...cef-v0.6.0) - 2026-12-12

### Added

- [**breaking**] upgrade wgpu to 31.0.1

### Fixed

- *(cef)* upgrade cef and cef-dll-sys to 158.0.0

### Other

- *(release)* prepare 0.6.0 against waterui 0.6.0
- allow waterui 0.6.x in dependency version requirements
- *(deps)* point waterui dependencies back to main
- *(deps)* use waterui_core::Str and crates.io wgpu-external-frame 0.4.1
- point waterui pins back to main
- import SerialDispatch from waterui-watcher-set
- *(input)* extract and cover CEF and WPE scroll delta sign negation
- point browser-cef/wpe waterui-accessibility back to main
- Merge remote-tracking branch 'origin/main' into refactor/4770-slim-core-ui
- *(engines)* implement typed WebViewController and accept OpenedWebView in webview realizations
- *(deps)* depend on waterui-accessibility
- gate macOS application FFI calls on cef-runtime
- expose WebView realization to backends without environment hooks
- follow the framework's typed-hooks head
- [**breaking**] browser engines realize WebView through hook types
- sync main with dev before single-trunk cutover
- setup standalone workspace files, CI workflows, and release-plz
