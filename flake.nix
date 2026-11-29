{
  description = "utatte: author, song and lyric as three waybar modules";

  outputs = _: {
    homeModules.utatte = ./utatte.nix;
    homeModules.default = ./utatte.nix;
  };
}
