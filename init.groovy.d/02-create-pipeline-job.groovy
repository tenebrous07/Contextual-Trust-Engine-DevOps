// =============================================================================
//  02-create-pipeline-job.groovy
//  Jenkins startup init script — auto-creates the trust-devops-pipeline job
// =============================================================================
//  This script runs on every Jenkins startup. It creates (or reconfigures)
//  the pipeline job so you never need to set it up manually through the UI.
//
//  What it does:
//    - Creates job "trust-devops-pipeline" if it doesn't exist
//    - Configures it to read Jenkinsfile from file:///workspace/source (the
//      mounted local project folder)
//    - Adds all build parameters (DEPLOYER_ROLE, DEPLOY_LOCATION, etc.)
//    - Safe to run repeatedly — skips creation if job already configured
// =============================================================================

import jenkins.model.*
import hudson.model.*
import org.jenkinsci.plugins.workflow.job.WorkflowJob
import org.jenkinsci.plugins.workflow.cps.CpsScmFlowDefinition
import hudson.plugins.git.GitSCM
import hudson.plugins.git.BranchSpec
import hudson.plugins.git.extensions.impl.CloneOption

def jenkins   = Jenkins.get()
def jobName   = 'trust-devops-pipeline'
def repoUrl   = 'file:///workspace/source'
def branchSpec = '*/main'

// ── Check if job exists and is already correctly configured ──────────────────
def existingJob = jenkins.getItem(jobName)

if (existingJob != null) {
    // Verify it's pointing to the right repo — update if not
    if (existingJob instanceof WorkflowJob) {
        def def_ = existingJob.getDefinition()
        if (def_ instanceof CpsScmFlowDefinition) {
            def scm = def_.getScm()
            if (scm instanceof GitSCM && scm.getUserRemoteConfigs()[0].getUrl() == repoUrl) {
                println "[INIT] ✅ Pipeline job '${jobName}' already configured correctly — skipping"
                return
            }
        }
        println "[INIT] ℹ️  Reconfiguring existing job '${jobName}' with correct SCM settings"
    }
}

// ── Create or reconfigure the pipeline job ───────────────────────────────────
try {
    WorkflowJob job = existingJob ?: jenkins.createProject(WorkflowJob, jobName)

    // Configure Git SCM pointing to the mounted local repo
    def gitScm = new GitSCM(
        GitSCM.createRepoList(repoUrl, null),       // remote config
        [new BranchSpec(branchSpec)],               // branch
        null,                                        // browser
        null,                                        // git tool
        []                                           // extensions
    )

    // Use Jenkinsfile from SCM (lightweight checkout = just fetch Jenkinsfile first)
    def flowDef = new CpsScmFlowDefinition(gitScm, 'Jenkinsfile')
    flowDef.setLightweight(true)
    job.setDefinition(flowDef)

    // ── Add build parameters ────────────────────────────────────────────────
    def paramDefs = [
        new ChoiceParameterDefinition(
            'DEPLOYER_ROLE',
            ['developer', 'admin', 'tester', 'guest', 'unknown'] as String[],
            'Who is triggering this deployment?'
        ),
        new ChoiceParameterDefinition(
            'DEPLOY_LOCATION',
            ['office', 'home', 'trusted', 'untrusted', 'blacklisted'] as String[],
            'Where is the deployer located?'
        ),
        new ChoiceParameterDefinition(
            'DEVICE_STATUS',
            ['secure', 'partially_secure', 'insecure', 'compromised'] as String[],
            'Device security status'
        ),
        new ChoiceParameterDefinition(
            'NETWORK_CONDITION',
            ['corporate_lan', 'corporate_vpn', 'home_network', 'public_wifi', 'unknown', 'tor_proxy'] as String[],
            'Current network condition'
        ),
    ]
    job.addProperty(new ParametersDefinitionProperty(paramDefs))

    job.save()
    println "[INIT] ✅ Pipeline job '${jobName}' created/updated successfully"
    println "[INIT]    Repo   : ${repoUrl}"
    println "[INIT]    Branch : ${branchSpec}"
    println "[INIT]    Script : Jenkinsfile"

} catch (Exception e) {
    println "[INIT] ⚠️  Could not create pipeline job: ${e.message}"
    println "[INIT]    This usually means a required plugin is not yet installed."
    println "[INIT]    Install 'Pipeline' and 'Git' plugins then restart Jenkins."
}
