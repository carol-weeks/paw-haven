# Paw Haven for Sona and other Linux systems, packaged with Nix.
# Uses the ready-built Linux version (PawHaven-Linux.tar.gz, made with
# "nvgt -c -plinux paw_haven.nvgt"), and gives it the libraries it needs.
# Speech goes to the running screen reader: Linda answers the Orca speak
# service the game uses, and so does Orca. With no screen reader running,
# it speaks through speech-dispatcher.
{ lib, stdenv, fetchurl, makeWrapper, bundle ? null
, dbus, libarchive, libx11, libxext, libxcursor, libxi, libxrandr, libxfixes
, libxscrnsaver, libxrender, libxinerama, libxkbcommon, wayland, libGL
, libpulseaudio, alsa-lib, pipewire, speechd-minimal, udev, libdecor }:

let
  version = "1.5.0";
  libs = [ dbus.lib libarchive.lib libx11 libxext libxcursor libxi libxrandr
    libxfixes libxscrnsaver libxrender libxinerama libxkbcommon wayland libGL
    libpulseaudio alsa-lib pipewire speechd-minimal udev.out libdecor ];
in stdenv.mkDerivation {
  pname = "paw-haven";
  inherit version;
  src = if bundle != null then bundle else fetchurl {
    url = "https://github.com/sona-groop/paw-haven/releases/download/v${version}/PawHaven-Linux.tar.gz";
    hash = "sha256-2t/wT3Ah7B8C+31IlrP392hzqcnPxlewgy27AgMm31g=";
  };
  sourceRoot = ".";
  nativeBuildInputs = [ makeWrapper ];
  # The game keeps its script at the end of the program file: leave it whole.
  dontStrip = true;
  dontPatchELF = true;
  installPhase = ''
    runHook preInstall
    mkdir -p $out/share/paw-haven $out/bin $out/share/applications
    cp -r PawHaven sounds pictures fonts README.txt $out/share/paw-haven/
    [ -e CREDITS.txt ] && cp CREDITS.txt $out/share/paw-haven/
    chmod +x $out/share/paw-haven/PawHaven
    makeWrapper $out/share/paw-haven/PawHaven $out/bin/paw-haven \
      --chdir $out/share/paw-haven \
      --prefix LD_LIBRARY_PATH : ${lib.makeLibraryPath libs}
    install -m644 ${./paw-haven.desktop} $out/share/applications/paw-haven.desktop
    runHook postInstall
  '';
  meta = {
    description = "Accessible pet adoption game, played by ear or by sight";
    homepage = "https://github.com/sona-groop/paw-haven";
    license = lib.licenses.agpl3Plus;
    platforms = [ "x86_64-linux" ];
    mainProgram = "paw-haven";
  };
}
