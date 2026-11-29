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

          rpathFlags = pkgsList:
            lib.concatMapStringsSep " " (p: "-rpath ${lib.getLib p}/lib") pkgsList;

          desktopLibs = [
            pkgs.alsa-lib
            pkgs.libva
            pkgs.fontconfig
            pkgs.libgbm
            pkgs.mesa
            pkgs.libglvnd
            pkgs.libxcb
            pkgs.glib
            pkgs.pango
            pkgs.gdk-pixbuf
            pkgs.gtk4
            pkgs.pipewire
            pkgs.systemdLibs
            pkgs.wayland
            pkgs.wayland-protocols
            pkgs.libxkbcommon
          ];

          desktopRpathLibs = [
            pkgs.libgbm
            pkgs.mesa
            pkgs.libglvnd
            pkgs.wayland
            pkgs.libxkbcommon
            pkgs.libxcb
            pkgs.libva
            pkgs.alsa-lib
            pkgs.pipewire
            pkgs.systemdLibs
            pkgs.fontconfig
            pkgs.gtk4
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
