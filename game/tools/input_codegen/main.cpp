#include "Emit.hpp"
#include "Validation.hpp"

#include <algorithm>
#include <array>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <map>
#include <regex>
#include <set>
#include <stdexcept>
#include <string_view>

namespace {
namespace fs = std::filesystem;

std::string Read(const fs::path& path)
{
    std::ifstream stream(path, std::ios::binary);
    if (!stream) throw std::runtime_error("Cannot read: " + path.string());
    return {std::istreambuf_iterator<char>(stream), {}};
}

void WriteChanged(const fs::path& path, const std::string& bytes)
{
    if (fs::exists(path) && Read(path) == bytes) return;
    if (path.has_parent_path()) fs::create_directories(path.parent_path());
    std::ofstream stream(path, std::ios::binary | std::ios::trunc);
    stream.exceptions(std::ios::failbit | std::ios::badbit);
    stream.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
    stream.close();
}

void Require(bool condition, const std::string& message)
{
    if (!condition) throw std::runtime_error(message);
}

fs::path RelativePath(const std::string& text, const std::string& message)
{
    // Use forward slashes and reject Windows drive/UNC paths even on POSIX.
    const fs::path path(std::u8string(text.begin(), text.end()));
    Require(!text.empty() && text.find_first_of("\\:") == std::string::npos &&
            !std::ranges::any_of(text, [](unsigned char ch) { return ch < 0x20; }) &&
            !path.has_root_path() && !path.filename().empty() && path.filename() != "." &&
            std::find(path.begin(), path.end(), fs::path("..")) == path.end(), message);
    return path.lexically_normal();
}

std::string GenericUtf8(const fs::path& path)
{
    const auto text = path.generic_u8string();
    return {text.begin(), text.end()};
}

fs::path ReadProjectAsset(const fs::path& config)
{
    std::string asset = "project_settings/input.canis";
    if (!config.empty()) {
        const auto yaml = LoadSingleYaml(Read(config));
        Require(yaml.IsNull() || yaml.IsMap(), "Project settings must be a mapping");
        std::set<std::string> seen;
        for (const auto& item : yaml) {
            Require(IsYamlString(item.first), "Project settings keys must be strings");
            const auto& key = item.first.Scalar();
            Require(seen.insert(key).second, "Duplicate YAML field: " + key);
            if (key == "inputAsset") {
                Require(IsYamlString(item.second), "inputAsset must be a project-relative path string");
                asset = item.second.Scalar();
            }
        }
    }
    return RelativePath(asset, "inputAsset must be a project-relative path without parent traversal: " + asset);
}

// Refuse symlinks inside tool-managed output trees. In particular, a stale
// staging ledger must never cause us to unlink a file outside the staging tree.
void CheckOutputPath(const fs::path& directory, const fs::path& relative)
{
    auto current = directory;
    Require(!fs::is_symlink(current), "Output directory is a symlink: " + current.string());
    for (const auto& part : relative) {
        current /= part;
        Require(!fs::is_symlink(current), "Output path is a symlink: " + current.string());
    }
}

void StageAsset(const fs::path& directory, const fs::path& relative, const std::string& bytes)
{
    auto stage = fs::absolute(directory).lexically_normal();
    if (stage.filename().empty()) stage = stage.parent_path();
    Require(stage.has_filename(), "--stage-dir must be a dedicated output directory");
    auto ledger = stage;
    ledger += ".input-codegen-path";
    Require(!fs::is_symlink(ledger), "Stage ledger is a symlink: " + ledger.string());
    if (fs::exists(ledger)) {
        const auto previous = RelativePath(Read(ledger), "Invalid staging ledger: " + ledger.string());
        if (previous != relative) {
            CheckOutputPath(stage, previous);
            const auto stale = stage / previous;
            if (fs::is_regular_file(stale)) {
                fs::remove(stale);
                for (auto parent = stale.parent_path(); parent != stage && fs::is_empty(parent); parent = parent.parent_path())
                    fs::remove(parent);
            }
        }
    }
    CheckOutputPath(stage, relative);
    WriteChanged(stage / relative, bytes);
    WriteChanged(ledger, GenericUtf8(relative));
}

std::string DepfilePath(const fs::path& path)
{
    std::string escaped;
    for (char ch : GenericUtf8(fs::absolute(path))) {
        switch (ch) {
            case ' ': case '\t': case '#': case '\\': escaped += '\\'; break;
            case '$': escaped += '$'; break;
            case '\r': case '\n': throw std::runtime_error("Newline in depfile path: " + path.string());
        }
        escaped += ch;
    }
    return escaped;
}

void WriteDepfile(const fs::path& path, const fs::path& target, const std::set<fs::path>& dependencies)
{
    auto rule = DepfilePath(target) + ':';
    for (const auto& dependency : dependencies) rule += ' ' + DepfilePath(dependency);
    WriteChanged(path, rule + '\n');
}

struct RecommendedConfiguration {
    fs::path source;
    fs::path relative;
    std::string bytes;
};

struct SteamExport {
    SteamConfigurations configurations;
    std::vector<RecommendedConfiguration> files;
};

SteamExport ReadSteamConfigurations(const fs::path& config)
{
    const auto yaml = LoadSingleYaml(Read(config));
    if (yaml.IsNull()) return {};
    Require(yaml.IsMap(), "Steam configurations must map device names to file paths");
    SteamExport result;
    const std::regex controller("controller_[a-z0-9_]+");
    for (const auto& entry : yaml) {
        Require(IsYamlString(entry.first) && std::regex_match(entry.first.Scalar(), controller), "Invalid Steam controller type");
        const auto& device = entry.first.Scalar();
        Require(IsYamlString(entry.second), "Unsafe Steam configuration path for " + device);
        const auto& text = entry.second.Scalar();
        Require(result.configurations.emplace(device, text).second, "Duplicate YAML field: " + device);
        const auto relative = RelativePath(text, "Unsafe Steam configuration path: " + text);
        Require(relative != "input_manifest.vdf" && relative != "game_actions.vdf",
                "Recommended Steam configuration overlaps generated output: " + text);
        const auto source = config.parent_path() / relative;
        Require(fs::is_regular_file(source), "Missing recommended Steam configuration: " + source.string());
        result.files.push_back({source, relative, Read(source)});
    }
    return result;
}
} // namespace

int main(int argc, char** argv)
{
    try {
        constexpr std::string_view usage =
            "CanisInputCodegen --output FILE (--input FILE | --source-root DIR [--project-config FILE])\n"
            "    [--steam-dir DIR] [--configurations FILE] [--stage-dir DIR] [--test-input FILE]\n"
            "    [--depfile FILE --dep-target FILE]\n";
        if (argc == 2 && std::string_view(argv[1]) == "--help") {
            std::cout << usage;
            return 0;
        }
        constexpr std::array<std::string_view, 10> options = {"--input", "--project-config", "--source-root", "--output",
            "--steam-dir", "--configurations", "--stage-dir", "--test-input", "--depfile", "--dep-target"};
        std::map<std::string, fs::path> args;
        for (int i = 1; i < argc; i += 2) {
            const std::string option = argv[i];
            if (i + 1 == argc || argv[i + 1][0] == '\0' || std::ranges::find(options, option) == options.end() ||
                !args.emplace(option, argv[i + 1]).second)
                throw std::runtime_error("Invalid argument: " + option);
        }
        Require(args.contains("--output") && (args.contains("--input") || args.contains("--source-root")), std::string(usage));
        Require(!args.contains("--input") || !args.contains("--project-config"), "Choose either --input or --project-config");
        Require(args.contains("--depfile") == args.contains("--dep-target"), "--depfile and --dep-target must be used together");

        std::set<fs::path> dependencies;
        fs::path source, relative;
        if (args.contains("--input")) {
            source = args.at("--input");
            if (args.contains("--stage-dir")) {
                Require(args.contains("--source-root"), "--stage-dir with --input requires --source-root");
                const auto root = fs::absolute(args.at("--source-root")).lexically_normal();
                const auto candidate = fs::absolute(source).lexically_normal().lexically_relative(root);
                relative = RelativePath(GenericUtf8(candidate), "--input must be within --source-root when staging");
            }
        } else {
            const auto config = args.contains("--project-config") ? args.at("--project-config") : fs::path{};
            if (!config.empty()) dependencies.insert(config);
            relative = ReadProjectAsset(config);
            source = args.at("--source-root") / relative;
        }
        dependencies.insert(source);
        const auto bytes = Read(source);
        const auto document = [&] {
            try {
                return ParseStrictInput(bytes);
            } catch (const std::exception& error) {
                throw std::runtime_error(source.string() + ": " + error.what());
            }
        }();
        const auto steam = args.contains("--configurations") ? ReadSteamConfigurations(args.at("--configurations")) : SteamExport{};
        if (args.contains("--configurations")) dependencies.insert(args.at("--configurations"));
        for (const auto& file : steam.files) dependencies.insert(file.source);

        WriteChanged(args.at("--output"), GenerateHeader(document));
        if (args.contains("--steam-dir")) {
            const auto& directory = args.at("--steam-dir");
            for (const auto& file : steam.files) {
                CheckOutputPath(directory, file.relative);
                WriteChanged(directory / file.relative, file.bytes);
            }
            CheckOutputPath(directory, "input_manifest.vdf");
            CheckOutputPath(directory, "game_actions.vdf");
            WriteChanged(directory / "input_manifest.vdf", GenerateSteamManifest(document, steam.configurations));
            WriteChanged(directory / "game_actions.vdf", GenerateSteamGameActions(document));
        }
        if (args.contains("--stage-dir")) StageAsset(args.at("--stage-dir"), relative, bytes);
        if (args.contains("--test-input")) WriteChanged(args.at("--test-input"), bytes);
        if (args.contains("--depfile")) WriteDepfile(args.at("--depfile"), args.at("--dep-target"), dependencies);
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "Input asset validation failed: " << error.what() << '\n';
        return 1;
    }
}
