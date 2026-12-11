#include "Emit.hpp"
#include "Sha256.hpp"

#include <algorithm>
#include <sstream>
#include <stdexcept>
#include <string_view>

namespace {
using Canis::ActionType;
using Canis::InputActionDefinition;
using Canis::InputDocument;
using Canis::InputMapDefinition;

std::string_view TypeName(ActionType type)
{
    switch (type) {
        case ActionType::Button: return "Button";
        case ActionType::Axis1D: return "Axis1D";
        case ActionType::Axis2D: return "Axis2D";
    }
    throw std::logic_error("Unknown action type after validation");
}

template<class Definition>
std::vector<const Definition*> Sorted(const std::vector<Definition>& definitions)
{
    std::vector<const Definition*> result;
    result.reserve(definitions.size());
    for (const auto& definition : definitions) result.push_back(&definition);
    std::ranges::sort(result, {}, &Definition::id);
    return result;
}
} // namespace

std::string GenerateHeader(const InputDocument& document)
{
    const auto maps = Sorted(document.maps);
    const auto actions = Sorted(document.actions);

    // Match the original json.dumps(..., sort_keys=True) byte stream. Validated
    // names are ASCII identifiers, so they need no JSON or C++ escaping.
    std::ostringstream schema;
    schema << "{\"actions\": [";
    const char* separator = "";
    for (const auto* action : actions) {
        schema << separator << '[' << action->map << ", " << action->id << ", \"" << action->name
               << "\", \"" << TypeName(action->type) << "\"]";
        separator = ", ";
    }
    schema << "], \"maps\": [";
    separator = "";
    for (const auto* map : maps) {
        schema << separator << '[' << map->id << ", \"" << map->name << "\"]";
        separator = ", ";
    }
    schema << "]}";

    std::ostringstream out;
    out << "// Generated. Edit the input asset, not this file.\n"
           "#pragma once\n"
           "#include <Canis/InputActions.hpp>\n"
           "enum class InputAction : uint32_t {\n";
    for (const auto* action : actions) out << "    " << action->name << " = " << action->id << "u,\n";
    out << "};\nenum class InputMap : uint32_t {\n";
    for (const auto* map : maps) out << "    " << map->name << " = " << map->id << "u,\n";
    out << "};\nnamespace Canis {\n"
           "template<> struct InputActionEnum<::InputAction> : std::true_type {};\n"
           "template<> struct InputMapEnum<::InputMap> : std::true_type {};\n"
           "}\nnamespace GeneratedInput {\n"
           "inline constexpr const char* Signature = \"" << Sha256(schema.str()) << "\";\n"
           "inline Canis::InputDocument Schema() {\n"
           "    Canis::InputDocument document;\n";
    for (const auto* map : maps)
        out << "    document.maps.push_back({" << map->id << "u, \"" << map->name << "\"});\n";
    for (const auto* action : actions)
        out << "    document.actions.push_back({" << action->id << "u, " << action->map << "u, \"" << action->name
            << "\", Canis::ActionType::" << TypeName(action->type) << ", {}});\n";
    out << "    return document;\n}\n}\n";
    return out.str();
}

namespace {

std::string Quote(std::string_view value)
{
    std::string quoted = "\"";
    for (unsigned char ch : value) {
        switch (ch) {
            case '"': quoted += "\\\""; break;
            case '\\': quoted += "\\\\"; break;
            case '\b': quoted += "\\b"; break;
            case '\f': quoted += "\\f"; break;
            case '\n': quoted += "\\n"; break;
            case '\r': quoted += "\\r"; break;
            case '\t': quoted += "\\t"; break;
            default:
                if (ch < 0x20) {
                    quoted += "\\u00";
                    quoted += "0123456789abcdef"[ch >> 4];
                    quoted += "0123456789abcdef"[ch & 0xf];
                } else {
                    quoted += static_cast<char>(ch);
                }
        }
    }
    return quoted + '"';
}

class VdfWriter {
public:
    template<class Contents>
    void Block(std::string_view name, Contents contents)
    {
        Line(Quote(name));
        Line("{");
        ++depth;
        contents();
        --depth;
        Line("}");
    }

    void Pair(std::string_view key, std::string_view value) { Line(Quote(key) + ' ' + Quote(value)); }
    std::string Text() const { return out.str(); }

private:
    void Line(const std::string& line) { out << std::string(depth * 4, ' ') << line << '\n'; }
    std::size_t depth = 0;
    std::ostringstream out;
};

std::string MapName(uint32_t id) { return "map_" + std::to_string(id); }
std::string ActionName(uint32_t id) { return "action_" + std::to_string(id); }

void WriteActionSet(VdfWriter& out, const InputMapDefinition& map,
                    const std::vector<const InputActionDefinition*>& actions, const InputMapDefinition* parent)
{
    out.Pair("title", '#' + MapName(map.id));
    std::string suffix;
    if (parent) {
        out.Pair("legacy_set", "0");
        out.Pair("set_layer", "1");
        out.Pair("parent_set_name", MapName(parent->id));
        suffix = "_on_" + std::to_string(parent->id);
    }

    const std::pair<ActionType, std::string_view> groups[] = {
        {ActionType::Button, "Button"}, {ActionType::Axis1D, "AnalogTrigger"}, {ActionType::Axis2D, "StickPadGyro"}};
    for (const auto& [type, group] : groups) {
        out.Block(group, [&] {
            for (const auto* action : actions) {
                if (action->type != type) continue;
                const auto name = ActionName(action->id);
                const auto title = '#' + name;
                if (type != ActionType::Axis2D) {
                    out.Pair(name + suffix, title);
                } else {
                    const bool mouse = std::ranges::any_of(action->bindings, [](const auto& binding) {
                        return binding.path == "Mouse/Delta";
                    });
                    out.Block(name + suffix, [&] {
                        out.Pair("title", title);
                        out.Pair("input_mode", mouse ? "absolute_mouse" : "joystick_move");
                    });
                }
            }
        });
    }
}

std::string GenerateSteam(const InputDocument& document, const SteamConfigurations* configurations)
{
    const auto maps = Sorted(document.maps);
    std::map<uint32_t, std::vector<const InputActionDefinition*>> authored, sorted;
    for (const auto* map : maps) {
        authored[map->id];
        sorted[map->id];
    }
    for (const auto& action : document.actions) authored.at(action.map).push_back(&action);
    for (const auto* action : Sorted(document.actions)) sorted.at(action->map).push_back(action);

    VdfWriter out;
    out.Block(configurations ? "Action Manifest" : "In Game Actions", [&] {
        if (configurations) {
            out.Block("configurations", [&] {
                for (const auto& [device, path] : *configurations) {
                    out.Block(device, [&] { out.Block("0", [&] { out.Pair("path", path); }); });
                }
            });
        }
        out.Block("actions", [&] {
            for (const auto* map : maps) {
                out.Block(MapName(map->id), [&] { WriteActionSet(out, *map, sorted.at(map->id), nullptr); });
            }
        });
        out.Block("action_layers", [&] {
            for (const auto* map : maps) {
                for (const auto* parent : maps) {
                    if (map == parent) continue;
                    out.Block("layer_" + std::to_string(parent->id) + '_' + std::to_string(map->id),
                              [&] { WriteActionSet(out, *map, sorted.at(map->id), parent); });
                }
            }
        });
        out.Block("localization", [&] {
            out.Block("english", [&] {
                for (const auto* map : maps) {
                    out.Pair(MapName(map->id), map->name);
                    // Unlike the definitions, the original exporter kept these in author order.
                    for (const auto* action : authored.at(map->id)) out.Pair(ActionName(action->id), action->name);
                }
            });
        });
    });
    return out.Text();
}
} // namespace

std::string GenerateSteamManifest(const InputDocument& document, const SteamConfigurations& configurations)
{
    return GenerateSteam(document, &configurations);
}

std::string GenerateSteamGameActions(const InputDocument& document)
{
    return GenerateSteam(document, nullptr);
}
