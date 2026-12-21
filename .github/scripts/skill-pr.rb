require "date"
require "json"
require "open3"
require "pathname"
require "set"
require "yaml"

MARKETPLACE = ".claude-plugin/marketplace.json"
DEFAULT_ENABLED_PLUGINS = %w[tdx-skills sql-skills workflow-skills].freeze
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
  entries = manifest["plugins"]
  abort "Marketplace plugins must be an array" unless entries.is_a?(Array)
  plugins = entries.to_h do |entry|
    name = entry.fetch("name")
    abort "Marketplace plugin name must be a nonempty string" unless name.is_a?(String) && !name.empty?
    [name, entry]
  end
  abort "Marketplace plugin names must be unique" unless entries.size == plugins.size
  plugins
end

def changed_plugins(paths, base_plugins, head_plugins)
  roots = paths.map { |path| path.split("/", 2).first }.to_set
  names = base_plugins.keys | head_plugins.keys
  names.select { |name| roots.include?(name) || base_plugins[name] != head_plugins[name] }.sort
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

def dependabot_npm_update?(paths)
  ENV["DEPENDABOT_NPM_PR"] == "true" && !paths.empty? &&
    paths.all? { |path| %w[package.json package-lock.json].include?(File.basename(path)) }
end

def validate_pr_body(affected, body)
  body = body.gsub(/<!--.*?-->/m, "")
  sections = body.split(/^##[ \t]+/).drop(1).to_h do |section|
    heading, text = section.split("\n", 2)
    [heading.strip, text.to_s.strip]
  end
  missing = SECTIONS.select { |heading| sections.fetch(heading, "").empty? }
  errors = missing.map { |heading| "Complete the PR section: #{heading}" }
  default_enabled = affected & DEFAULT_ENABLED_PLUGINS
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
abort "Usage: skill-pr.rb validate BASE_SHA HEAD_SHA" unless mode == "validate" && base && head
merge_base = git("merge-base", base, head).strip
paths = git("diff", "--name-only", "--no-renames", "-z", merge_base, head, "--").split("\0")
base_plugins = parse_marketplace(JSON.parse(git("show", "#{merge_base}:#{MARKETPLACE}")))
head_plugins = parse_marketplace(JSON.parse(git("show", "#{head}:#{MARKETPLACE}")))
affected = changed_plugins(paths, base_plugins, head_plugins)

skill_paths = paths.select { |path| File.basename(path) == "SKILL.md" }
if paths.include?(MARKETPLACE) || !skill_paths.empty? || !affected.empty?
  head_files = git("ls-tree", "-r", "--name-only", "-z", head).split("\0").to_set
  errors = dependabot_npm_update?(paths) ? [] : validate_pr_body(affected, ENV.fetch("PR_BODY", ""))
  existing_skill_paths = skill_paths.select { |path| head_files.include?(path) }
  errors.concat(existing_skill_paths.map { |path| validate_skill(head, path) }.compact)
  errors.concat(validate_marketplace(head_plugins, head_files)) if paths.include?(MARKETPLACE) || !skill_paths.empty?
  abort errors.join("\n") unless errors.empty?
end

puts "Skill PR validation passed"
