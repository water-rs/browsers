FROM debian:bookworm

ARG MINIMUM_CLANG=18
ARG DEBIAN_FRONTEND=noninteractive

# Install base tools and pin the requested LLVM major via its official keyring.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        gnupg \
    && curl -fsSL https://apt.llvm.org/llvm-snapshot.gpg.key \
        -o /usr/share/keyrings/apt.llvm.org.asc \
    && test "$(gpg --show-keys --with-colons /usr/share/keyrings/apt.llvm.org.asc | awk -F: '/^fpr:/ {print $10; exit}')" = "6084F3CF814B57C1CF12EFD515CF4D18AF4F7421" \
    && echo "deb [signed-by=/usr/share/keyrings/apt.llvm.org.asc] https://apt.llvm.org/bookworm/ llvm-toolchain-bookworm-${MINIMUM_CLANG} main" \
        > /etc/apt/sources.list.d/llvm-toolchain.list \
    && echo "deb http://deb.debian.org/debian bookworm-backports main" \
        > /etc/apt/sources.list.d/bookworm-backports.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
        autoconf \
        automake \
        autopoint \
        autotools-dev \
        binutils \
        bison \
        bubblewrap \
        clang-${MINIMUM_CLANG} \
        cmake \
        dpkg-dev \
        flex \
        flite1-dev \
        g++-12 \
        gawk \
        gcc-12 \
        gdb \
        gettext \
        gh \
        git \
        gobject-introspection \
        gperf \
        gsettings-desktop-schemas \
        gsettings-desktop-schemas-dev \
        gstreamer1.0-gl \
        gstreamer1.0-libav \
        gstreamer1.0-plugins-bad \
        gstreamer1.0-plugins-base \
        gstreamer1.0-plugins-good \
        gstreamer1.0-plugins-ugly \
        gstreamer1.0-pulseaudio \
        intltool \
        itstool \
        jq \
        libaom-dev \
        libasound2-dev \
        libatk-bridge2.0-dev \
        libatk1.0-dev \
        libavif-dev \
        libbz2-dev \
        libcairo2-dev \
        libegl-dev \
        libegl-mesa0 \
        libegl1-mesa-dev \
        libenchant-2-dev \
        libepoxy-dev \
        libevent-dev \
        libexpat1-dev \
        libfile-copy-recursive-perl \
        libfontconfig1-dev \
        libgbm-dev \
        libgcrypt20-dev \
        libgdk-pixbuf-2.0-dev \
        libgirepository1.0-dev \
        libgles2-mesa-dev \
        libglib2.0-bin \
        libglib2.0-dev \
        libgnutls28-dev \
        libgstreamer-plugins-bad1.0-dev \
        libgstreamer-plugins-base1.0-dev \
        libgstreamer1.0-dev \
        libgtk-4-dev \
        libharfbuzz-dev \
        libhyphen-dev \
        libicu-dev \
        libinput-dev \
        libjpeg-dev \
        libjson-glib-dev \
        libkate-dev \
        liblcms2-dev \
        libmanette-0.2-dev \
        libmount-dev \
        libnghttp2-dev \
        libopenjp2-7-dev \
        libopenxr-dev \
        libopus-dev \
        liborc-0.4-dev \
        libp11-kit-dev \
        libpango1.0-dev \
        libpipewire-0.3-dev \
        libpng-dev \
        libproxy-dev \
        libpsl-dev \
        libpulse-dev \
        libseccomp-dev \
        libsoup-3.0-dev \
        libsqlite3-dev \
        libsrtp2-dev \
        libssl-dev \
        libsysprof-capture-4-dev \
        libsystemd-dev \
        libtasn1-6-dev \
        libtheora-dev \
        libtool \
        libtool-bin \
        libudev-dev \
        libunwind-dev \
        libva-dev \
        libvorbis-dev \
        libvpx-dev \
        libvulkan-volk-dev \
        libvulkan1 \
        libwayland-dev \
        libwebp-dev \
        libwoff-dev \
        libxcb-cursor-dev \
        libxcb-glx0-dev \
        libxcb-xkb-dev \
        libxcb1-dev \
        libxkbcommon-dev \
        libxml-libxml-perl \
        libxml2-dev \
        libxml2-utils \
        libxrandr-dev \
        libxslt1-dev \
        libyuv-dev \
        mesa-common-dev \
        meson \
        nasm \
        ninja-build \
        p11-kit \
        patchelf \
        patch \
        pax-utils \
        pkg-config \
        python3 \
        python3-dev \
        python3-gi \
        python3-setuptools \
        ruby \
        ruby-highline \
        ruby-json \
        unifdef \
        unzip \
        uuid-dev \
        vulkan-tools \
        wayland-protocols \
        xdg-dbus-proxy \
        xz-utils \
        yasm \
        zlib1g-dev \
        zstd \
    && apt-get install -y --no-install-recommends -t bookworm-backports \
        libdrm-dev \
        mesa-vulkan-drivers \
    && XDG_RUNTIME_DIR=/tmp vulkaninfo 2>/dev/null | grep -Eq 'shaderFloat16[[:space:]]*=[[:space:]]*true' \
    && rm -rf /var/lib/apt/lists/*

ENV CC="clang-${MINIMUM_CLANG}" \
    CXX="clang++-${MINIMUM_CLANG}" \
    WATERUI_WPE_PREBAKED="1"
