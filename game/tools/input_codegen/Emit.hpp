#pragma once

#include <Canis/InputActions.hpp>
#include <map>
#include <string>

std::string GenerateHeader(const Canis::InputDocument& document);
using SteamConfigurations = std::map<std::string, std::string>;
std::string GenerateSteamManifest(const Canis::InputDocument& document, const SteamConfigurations& configurations);
std::string GenerateSteamGameActions(const Canis::InputDocument& document);
