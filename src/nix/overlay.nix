final: prev:

let
  libllvm = prev.llvmPackages_circt.libllvm.override { buildSharedLibs = true; };
  mlir = prev.llvmPackages_circt.mlir.override { buildSharedLibs = true; };
  circt = prev.circt.override {
    inherit libllvm mlir;
    buildSharedLibs = true;
  };
in
{
  mill = prev.millVersions.mill_1_1_2.override { jre = final.jdk25; };
  circt-install = final.callPackage ./pkgs/circt-install.nix { inherit circt; };
  mlir-install = final.callPackage ./pkgs/mlir-install.nix { inherit libllvm mlir; };
}
