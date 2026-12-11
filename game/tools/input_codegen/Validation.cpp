#include "Validation.hpp"

#include <cmath>
#include <regex>
#include <stdexcept>
#include <string_view>

namespace {
enum class ScalarKind { String, Integer, Real, Boolean, Other };

ScalarKind Kind(const YAML::Node& node)
{
    if (!node.IsScalar()) return ScalarKind::Other;
    const auto& tag = node.Tag();
    if (tag == "!" || tag == "tag:yaml.org,2002:str") return ScalarKind::String;
    if (tag == "tag:yaml.org,2002:int") return ScalarKind::Integer;
    if (tag == "tag:yaml.org,2002:float") return ScalarKind::Real;
    if (tag == "tag:yaml.org,2002:bool") return ScalarKind::Boolean;
    if (tag != "?") return ScalarKind::Other;

    // yaml-cpp does not resolve plain scalars to semantic tags. Preserve the
    // old authoring validator's YAML 1.1 scalar distinctions at this boundary.
    static const std::regex boolean("yes|Yes|YES|no|No|NO|true|True|TRUE|false|False|FALSE|on|On|ON|off|Off|OFF");
    static const std::regex integer(R"([-+]?(?:0b[01_]+|0[0-7_]+|0|[1-9][0-9_]*|0x[0-9a-fA-F_]+|[1-9][0-9_]*(?::[0-5]?[0-9])+))");
    static const std::regex real(R"([-+]?[0-9][0-9_]*\.[0-9_]*(?:[eE][-+][0-9]+)?|\.[0-9][0-9_]*(?:[eE][-+][0-9]+)?|[-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+\.[0-9_]*|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN))");
    static const std::regex other(R"(~|null|Null|NULL|[0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{4}-[0-9]{1,2}-[0-9]{1,2}(?:[Tt]|[ \t]+)[0-9]{1,2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]*)?(?:[ \t]*(?:Z|[-+][0-9]{1,2}(?::[0-9]{2})?))?)");
    const auto& value = node.Scalar();
    if (std::regex_match(value, boolean)) return ScalarKind::Boolean;
    if (std::regex_match(value, integer)) return ScalarKind::Integer;
    if (std::regex_match(value, real)) return ScalarKind::Real;
    if (std::regex_match(value, other)) return ScalarKind::Other;
    return ScalarKind::String;
}

[[noreturn]] void Invalid(std::string_view field)
{
    throw std::runtime_error("Invalid " + std::string(field) + " in input document");
}

void Check(const YAML::Node& node, ScalarKind expected, std::string_view field)
{
    if (node.IsDefined() && Kind(node) != expected) Invalid(field);
}

void CheckNumber(const YAML::Node& node, std::string_view field)
{
    if (!node.IsDefined()) return;
    const auto kind = Kind(node);
    if (kind != ScalarKind::Integer && kind != ScalarKind::Real) Invalid(field);
    // Read the same type the runtime consumes. A failed/overflowing conversion
    // would otherwise be silently replaced with the runtime default.
    float value = 0.0f;
    if (!YAML::convert<float>::decode(node, value) || !std::isfinite(value)) Invalid(field);
}

void CheckCollectionTag(const YAML::Node& node, std::string_view standardTag)
{
    const auto& tag = node.Tag();
    if (tag != "?" && tag != "!" && tag != standardTag)
        throw std::runtime_error("Unsupported YAML tag: " + tag);
}

void CheckKeys(const YAML::Node& map)
{
    CheckCollectionTag(map, "tag:yaml.org,2002:map");
    for (const auto& entry : map)
        Check(entry.first, ScalarKind::String, "mapping key");
}

bool IsSequence(const YAML::Node& node)
{
    if (!node.IsDefined() || !node.IsSequence()) return false;
    CheckCollectionTag(node, "tag:yaml.org,2002:seq");
    return true;
}

void CheckBinding(const YAML::Node& binding)
{
    if (!binding.IsMap()) return;
    CheckKeys(binding);
    Check(binding["id"], ScalarKind::Integer, "binding id");
    for (const char* field : {"scheme", "path", "iconOverride"}) Check(binding[field], ScalarKind::String, field);
    for (const char* field : {"invert", "primaryPrompt"}) {
        const auto value = binding[field];
        Check(value, ScalarKind::Boolean, field);
        bool decoded = false;
        if (value.IsDefined() && !YAML::convert<bool>::decode(value, decoded)) Invalid(field);
    }
    for (const char* field : {"deadZone", "scale", "pressThreshold", "releaseThreshold"}) CheckNumber(binding[field], field);
    const auto parts = binding["parts"];
    if (parts.IsDefined() && parts.IsMap()) {
        CheckKeys(parts);
        for (const auto& entry : parts) Check(entry.second, ScalarKind::String, "composite part");
    }
}

void CheckAction(const YAML::Node& action)
{
    if (!action.IsMap()) return;
    CheckKeys(action);
    Check(action["id"], ScalarKind::Integer, "action id");
    Check(action["name"], ScalarKind::String, "action name");
    Check(action["type"], ScalarKind::String, "action type");
    const auto bindings = action["bindings"];
    if (IsSequence(bindings))
        for (const auto& binding : bindings) CheckBinding(binding);
}

void CheckMap(const YAML::Node& map)
{
    if (!map.IsMap()) return;
    CheckKeys(map);
    Check(map["id"], ScalarKind::Integer, "map id");
    Check(map["name"], ScalarKind::String, "map name");
    const auto actions = map["actions"];
    if (IsSequence(actions))
        for (const auto& action : actions) CheckAction(action);
}

void CheckScalarTypes(const YAML::Node& root)
{
    if (!root.IsMap()) return;
    CheckKeys(root);
    Check(root["version"], ScalarKind::Integer, "version");
    const auto reserved = root["reservedIds"];
    if (IsSequence(reserved))
        for (const auto& id : reserved) Check(id, ScalarKind::Integer, "reserved id");
    const auto maps = root["maps"];
    if (IsSequence(maps))
        for (const auto& map : maps) CheckMap(map);
}
} // namespace

YAML::Node LoadSingleYaml(const std::string& bytes)
{
    const auto documents = YAML::LoadAll(bytes);
    if (documents.size() > 1) throw std::runtime_error("Expected a single YAML document");
    return documents.empty() ? YAML::Node{} : documents.front();
}

bool IsYamlString(const YAML::Node& node)
{
    return Kind(node) == ScalarKind::String;
}

Canis::InputDocument ParseStrictInput(const std::string& bytes)
{
    CheckScalarTypes(LoadSingleYaml(bytes));
    // Required fields/structure, identities, controls, schemes, composite
    // semantics and processor ranges remain owned by the shared parser.
    Canis::InputDocument document;
    std::string error;
    if (!Canis::ParseInputDocument(bytes, document, error)) throw std::runtime_error(error);
    return document;
}
