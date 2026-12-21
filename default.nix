# nix-build: builds Paw Haven for Linux from PawHaven-Linux.tar.gz
# in this folder if it is here, otherwise from the GitHub release.
{ pkgs ? import <nixpkgs> {} }:
let local = ./PawHaven-Linux.tar.gz;
in pkgs.callPackage ./sona/package.nix {
  bundle = if builtins.pathExists local then local else null;
}
