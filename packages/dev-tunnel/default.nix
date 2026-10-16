{
  writeShellApplication,
  python3Packages,
  python3,
  cloudflared,
  ...
}:
let
  pythonEnv = python3.buildEnv.override {
    extraLibs = builtins.attrValues { inherit (python3Packages) pyyaml typer; };
  };
in
writeShellApplication rec {
  name = "dev_tunnel";
  runtimeInputs = [
    pythonEnv
    cloudflared
  ];
  passthru = { inherit runtimeInputs; };
  text = ''
    python3 ${./src}/dev-tunnel.py "$@"
  '';

}
