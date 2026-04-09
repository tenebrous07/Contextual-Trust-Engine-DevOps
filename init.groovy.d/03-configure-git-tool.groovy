// =============================================================================
//  03-configure-git-tool.groovy
//  Jenkins startup init script — auto-registers the system git binary
// =============================================================================
//
//  Fixes: "Selected Git installation does not exist. Using Default"
//         "The recommended git tool is: NONE"
//
//  Root cause: Jenkins shows this warning when no git tool is configured in
//  Manage Jenkins → Global Tool Configuration → Git installations.
//  Without a registered git tool, Jenkins falls back to the PATH git, which
//  works but generates the noisy warning on every build.
//
//  This script finds the git binary in PATH and registers it as the
//  "Default" git installation so the warning disappears.
// =============================================================================

import jenkins.model.Jenkins
import hudson.plugins.git.GitTool
import hudson.tools.InstallSourceProperty

def jenkins = Jenkins.get()

// Find git binary location
def gitPath = 'git'  // default: rely on PATH
['git', '/usr/bin/git', '/usr/local/bin/git'].each { path ->
    try {
        def proc = [path, '--version'].execute()
        proc.waitFor()
        if (proc.exitValue() == 0) {
            gitPath = path
        }
    } catch (ignored) {}
}

// Check if a git tool is already configured
def gitDesc = jenkins.getDescriptorByType(GitTool.DescriptorImpl)
def existing = gitDesc.getInstallations()

if (existing.length > 0) {
    println "[INIT] ✅ Git tool already configured (${existing.length} installation(s) — skipping)"
    return
}

// Register git as "Default" installation
def gitInstall = new GitTool('Default', gitPath, [])
gitDesc.setInstallations(gitInstall)
gitDesc.save()

println "[INIT] ✅ Git tool registered: 'Default' → ${gitPath}"
println "[INIT]    This suppresses the 'recommended git tool is NONE' warning"
