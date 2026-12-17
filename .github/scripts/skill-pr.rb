require "date"
require "json"
require "open3"
require "pathname"
require "set"
require "yaml"

MARKETPLACE = ".claude-plugin/marketplace.json"
POLICY = JSON.parse(File.read(File.expand_path("../skill-reviewers.json", __dir__)))
SECTIONS = [
  "Customer use case",
  "Quality verification",
  "Owner, support, and handoff",
  "Impact on existing users"
].freeze

def git(*args)
  output, error, status = Open3.capture3("git", *args)
  abort error unless status.success?
  output
end

def parse_marketplace(manifest)
  metadata = manifest.dup
  entries = metadata.delete("plugins")
  abort "Marketplace plugins must be an array" unless entries.is_a?(Array)
  plugins = entries.to_h do |entry|
    name = entry.fetch("name")
    abort "Marketplace plugin name must be a nonempty string" unless name.is_a?(String) && !name.empty?
    [name, entry]
  end
  abort "Marketplace plugin names must be unique" unless entries.size == plugins.size
  [metadata, plugins]
end

def route(paths, plugin_names, changed_entries, shared_metadata_changed)
  direct_paths = paths - [MARKETPLACE, "README.md"]
  plugin_roots = direct_paths.map { |path| path.split("/", 2).first }
  affected = (plugin_roots & plugin_names) | changed_entries
  teams = POLICY.fetch("engineering_teams")
  fallback = POLICY.fetch("fallback_teams")
  selected = affected.flat_map { |plugin| Array(teams.fetch(plugin, fallback)) }
  use_fallback = shared_metadata_changed || !(plugin_roots - plugin_names).empty? ||
                 (paths.include?("README.md") && affected.empty?)
  selected.concat(fallback) if use_fallback
  product = POLICY.fetch("product_reviewers")

  {
    "changed_plugins" => affected.sort,
    "team_reviewers" => selected.uniq.sort,
    "reviewers" => affected.flat_map { |plugin| product.fetch(plugin, []) }.uniq.sort
  }
end

def route_changes(paths, base_manifest, head_manifest)
  base_metadata, base_plugins = parse_marketplace(base_manifest)
  head_metadata, head_plugins = parse_marketplace(head_manifest)
  plugin_names = base_plugins.keys | head_plugins.keys
  changed_entries = plugin_names.select { |name| base_plugins[name] != head_plugins[name] }
  [route(paths, plugin_names, changed_entries, base_metadata != head_metadata), head_plugins]
end

def validate_skill(revision, path)
  lines = git("show", "#{revision}:#{path}").lines
  return "#{path}: missing YAML front matter" unless lines.shift.to_s.chomp == "---"

  ending = lines.index { |line| line.chomp == "---" }
  return "#{path}: unclosed YAML front matter" unless ending

  data = YAML.safe_load(lines.take(ending).join, permitted_classes: [Date])
  fields = %w[name description]
  valid = data.is_a?(Hash) && fields.all? { |key| data[key].is_a?(String) && !data[key].strip.empty? }
  "#{path}: YAML front matter must have a name and description" unless valid
rescue Psych::Exception => error
  "#{path}: invalid YAML front matter (#{error.class})"
end

def validate_pr_body(affected, body)
  body = body.gsub(/<!--.*?-->/m, "")
  sections = body.split(/^##[ \t]+/).drop(1).to_h do |section|
    heading, text = section.split("\n", 2)
    [heading.strip, text.to_s.strip]
  end
  missing = SECTIONS.select { |heading| sections.fetch(heading, "").empty? }
  errors = missing.map { |heading| "Complete the PR section: #{heading}" }
  default_enabled = affected & POLICY.fetch("default_enabled_plugins")
  if !default_enabled.empty? && !sections.fetch("Owner, support, and handoff", "").match?(/@treasure-data\/[a-z0-9-]+/i)
    errors << "Name the Engineering team responsible for the default-enabled plugin(s): #{default_enabled.join(', ')}"
  end
  errors
end

def validate_marketplace(plugins, head_files)
  errors = []
  plugins.each do |name, entry|
    source = entry.fetch("source", ".")
    skills = entry.fetch("skills", [])
    unless source.is_a?(String) && skills.is_a?(Array) && skills.all? { |path| path.is_a?(String) }
      errors << "#{name}: source and skill paths must be strings"
      next
    end
    skills.each do |skill|
      path = Pathname.new(File.join(source, skill, "SKILL.md")).cleanpath
      unless path.relative? && !path.to_s.start_with?("../") && head_files.include?(path.to_s)
        errors << "#{name}: missing skill at #{path}"
      end
    end
  end
  errors
end

mode, base, head = ARGV
if mode == "route"
  input = JSON.parse($stdin.read)
  routing, = route_changes(input.fetch("paths"), input.fetch("base_marketplace"), input.fetch("head_marketplace"))
  puts JSON.generate(routing)
  exit
end

abort "Usage: skill-pr.rb validate BASE_SHA HEAD_SHA" unless mode == "validate" && base && head
merge_base = git("merge-base", base, head).strip
paths = git("diff", "--name-only", "--no-renames", "-z", merge_base, head, "--").split("\0")
base_manifest = JSON.parse(git("show", "#{merge_base}:#{MARKETPLACE}"))
head_manifest = JSON.parse(git("show", "#{head}:#{MARKETPLACE}"))
routing, head_plugins = route_changes(paths, base_manifest, head_manifest)

skill_paths = paths.select { |path| File.basename(path) == "SKILL.md" }
if paths.include?(MARKETPLACE) || !skill_paths.empty? || !routing.fetch("changed_plugins").empty?
  head_files = git("ls-tree", "-r", "--name-only", "-z", head).split("\0").to_set
  errors = validate_pr_body(routing.fetch("changed_plugins"), ENV.fetch("PR_BODY", ""))
  existing_skill_paths = skill_paths.select { |path| head_files.include?(path) }
  errors.concat(existing_skill_paths.map { |path| validate_skill(head, path) }.compact)
  errors.concat(validate_marketplace(head_plugins, head_files)) if paths.include?(MARKETPLACE) || !skill_paths.empty?
  abort errors.join("\n") unless errors.empty?
end

puts "Skill PR validation passed"
