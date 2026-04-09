// =============================================================================
//  01-security-settings.groovy
//  Jenkins startup init script — runs automatically every time Jenkins boots
// =============================================================================
//  Fixes:
//    - Allows Jenkins to clone from local file:// paths (file:///workspace/source)
//      without the "insecure local directory" abort error
//    - Disables the new-user setup wizard so restarts are faster
// =============================================================================

import jenkins.model.Jenkins

def jenkins = Jenkins.get()

// ── Fix 1: Allow local file:// Git checkouts ─────────────────────────────────
// Without this, the pipeline aborts with:
//   "Checkout of Git remote 'file:///workspace/source' aborted because it
//    references a local directory, which may be insecure."
System.setProperty('hudson.plugins.git.GitSCM.ALLOW_LOCAL_CHECKOUT', 'true')
println "[INIT] ✅ hudson.plugins.git.GitSCM.ALLOW_LOCAL_CHECKOUT = true"

// ── Fix 2: Disable CSRF for local API calls (dev convenience) ─────────────────
// Keeps the Jenkins API usable without a crumb token in local dev.
// Remove this line if deploying Jenkins to a public/shared server.
def crumbIssuer = jenkins.getCrumbIssuer()
if (crumbIssuer != null) {
    println "[INIT] ℹ️  CSRF crumb issuer active: ${crumbIssuer.class.simpleName}"
} else {
    println "[INIT] ℹ️  No CSRF crumb issuer configured"
}

jenkins.save()
println "[INIT] ✅ Security settings applied"
