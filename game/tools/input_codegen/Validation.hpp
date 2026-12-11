#pragma once

#include <Canis/InputActions.hpp>
#include <yaml-cpp/yaml.h>
#include <string>

YAML::Node LoadSingleYaml(const std::string& bytes);
bool IsYamlString(const YAML::Node& node);
Canis::InputDocument ParseStrictInput(const std::string& bytes);
