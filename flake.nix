{
  description = "Locked Linux CI and native bridge dependencies for water-rs/browsers";

  inputs = {
    # Pin stable NixOS (glibc 2.42) rather than rolling nixos-unstable (glibc 2.43+):
    # glibc 2.43+ versions standard libm symbols (acosf/asinf/atan2f/cosh/sinh) that
    # rustup's host-glibc rustc cannot dlopen when loading proc-macro .so crates.
    nixpkgs.url = "https://channels.nixos.org/nixos-26.05/nixexprs.tar.xz";
  };

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" ];
      forAllSystems = f: nixpkgs.lib.genAttrs systems (system: f system);
    in
    {
      packages = forAllSystems (system:
        let
          pkgs = import nixpkgs { inherit system; };
        in
        {
          runtime-fonts-conf = pkgs.makeFontsConf {
            fontDirectories = [
              pkgs.noto-fonts
              pkgs.noto-fonts-cjk-sans
            ];
          };
        }
      );

      devShells = forAllSystems (system:
        let
          pkgs = import nixpkgs { inherit system; };
          inherit (pkgs) lib;

          # `--disable-new-dtags` emits DT_RPATH rather than DT_RUNPATH so
          # process-wide dynamic lookup covers transitive DT_NEEDED entries of
          # prebuilt Chromium/CEF shared libraries (`libcef.so`) without setting
          # a global `LD_LIBRARY_PATH`.
          rpathFlags = pkgsList:
            "--disable-new-dtags " + lib.concatMapStringsSep " " (p: "-rpath ${lib.getLib p}/lib") pkgsList;

          desktopLibs = [
            pkgs.alsa-lib
            pkgs.at-spi2-atk
            pkgs.at-spi2-core
            pkgs.atk
            pkgs.cairo
            pkgs.cups
            pkgs.dbus
            pkgs.expat
            pkgs.fontconfig
            pkgs.gdk-pixbuf
            pkgs.glib
            pkgs.gtk4
            pkgs.libdrm
            pkgs.libgbm
            pkgs.libglvnd
            pkgs.libva
            pkgs.libx11
            pkgs.libxcb
            pkgs.libxcomposite
            pkgs.libxdamage
            pkgs.libxext
            pkgs.libxfixes
            pkgs.libxkbcommon
            pkgs.libxrandr
            pkgs.libxshmfence
            pkgs.mesa
            pkgs.nspr
            pkgs.nss
            pkgs.pango
            pkgs.pipewire
            pkgs.stdenv.cc.cc.lib
            pkgs.systemdLibs
            pkgs.wayland
            pkgs.wayland-protocols
            pkgs.zlib
          ];

          desktopRpathLibs = [
            pkgs.alsa-lib
            pkgs.at-spi2-atk
            pkgs.at-spi2-core
            pkgs.atk
            pkgs.cairo
            pkgs.cups
            pkgs.dbus
            pkgs.expat
            pkgs.fontconfig
            pkgs.gdk-pixbuf
            pkgs.glib
            pkgs.gtk4
            pkgs.libdrm
            pkgs.libgbm
            pkgs.libglvnd
            pkgs.libva
            pkgs.libx11
            pkgs.libxcb
            pkgs.libxcomposite
            pkgs.libxdamage
            pkgs.libxext
            pkgs.libxfixes
            pkgs.libxkbcommon
            pkgs.libxrandr
            pkgs.libxshmfence
            pkgs.mesa
            pkgs.nspr
            pkgs.nss
            pkgs.pango
            pkgs.pipewire
            pkgs.stdenv.cc.cc.lib
            pkgs.systemdLibs
            pkgs.wayland
            pkgs.zlib
          ];

          gpuLibs = [
            pkgs.vulkan-loader
            pkgs.vulkan-headers
            pkgs.mesa
          ];

          gpuRpathLibs = [
            pkgs.vulkan-loader
            pkgs.mesa
          ];

          fontsConf = self.packages.${system}.runtime-fonts-conf;
          icdArch = if pkgs.stdenv.hostPlatform.isx86_64 then "x86_64" else "aarch64";
          lavapipeIcd = "${lib.getLib pkgs.mesa}/share/vulkan/icd.d/lvp_icd.${icdArch}.json";
        in
        {
          default = pkgs.mkShell {
            nativeBuildInputs = [
              pkgs.pkg-config
              pkgs.nasm
              pkgs.spirv-tools
              pkgs.xvfb-run
              pkgs.xorg-server
              pkgs.xauth
            ];
            buildInputs = desktopLibs ++ gpuLibs;
            FONTCONFIG_FILE = "${fontsConf}";
            VK_DRIVER_FILES = lavapipeIcd;
            VK_ICD_FILENAMES = lavapipeIcd;
            WGPU_BACKEND = "vulkan";
            GALLIUM_OVERRIDE_CPU_CAPS = "avx";
            NIX_LDFLAGS = rpathFlags (desktopRpathLibs ++ gpuRpathLibs);
          };

          desktop = pkgs.mkShell {
            nativeBuildInputs = [
              pkgs.pkg-config
              pkgs.nasm
              pkgs.spirv-tools
            ];
            buildInputs = desktopLibs;
            WATERUI_NIX_RPATH_LDFLAGS = rpathFlags desktopRpathLibs;
          };

          gpu = pkgs.mkShell {
            nativeBuildInputs = [ pkgs.pkg-config ];
            buildInputs = gpuLibs;
            WATERUI_NIX_MESA_LIB = "${lib.getLib pkgs.mesa}";
            WATERUI_NIX_RPATH_LDFLAGS = rpathFlags gpuRpathLibs;
            WGPU_BACKEND = "vulkan";
            GALLIUM_OVERRIDE_CPU_CAPS = "avx";
          };

          extra-xvfb = pkgs.mkShellNoCC {
            packages = [
              pkgs.xvfb-run
              pkgs.xorg-server
              pkgs.xauth
            ];
          };
        }
      );
    };
}
