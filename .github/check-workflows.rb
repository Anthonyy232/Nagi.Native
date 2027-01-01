require "yaml"

Dir[".github/workflows/*.{yml,yaml}"].each do |path|
  text = File.read(path)
  YAML.safe_load(text).fetch("jobs").each do |name, job|
    timeout = job["timeout-minutes"]
    abort "#{path}: #{name} needs a positive timeout" unless timeout.is_a?(Integer) && timeout.positive?
    job.fetch("steps").each do |step|
      ref = step["uses"]
      next unless ref
      next if ref.match?(/@[0-9a-f]{40}\z/) && text.match?(/uses: #{Regexp.escape(ref)} +# v\d+\.\d+\.\d+$/)

      abort "#{path}: pin #{ref} to a full commit SHA followed by its version"
    end
  end
end
