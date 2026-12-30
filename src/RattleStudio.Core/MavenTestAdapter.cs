using System.Text.RegularExpressions;

namespace RattleStudio.Core;

/// <summary>Single-module Maven Surefire test integration. Counts come from this process's final summary, never from old XML.</summary>
public sealed class MavenTestAdapter : IFrameworkAdapter
{
    public string Id => "maven-test";
    public ProcessSpec Plan(string workspace, TimeSpan timeout)
    {
        var args=new List<string> {"--batch-mode","--no-transfer-progress","-Dstyle.color=never",
            "-Dsurefire.reportNameSuffix=rattle-"+Guid.NewGuid().ToString("N"),"test"};
        var settings=Environment.GetEnvironmentVariable("RATTLE_STUDIO_MAVEN_SETTINGS");
        var repository=Environment.GetEnvironmentVariable("RATTLE_STUDIO_MAVEN_REPOSITORY");
        if(!string.IsNullOrWhiteSpace(settings)) args.InsertRange(0,["--settings",settings]);
        if(!string.IsNullOrWhiteSpace(repository)) args.Insert(0,"-Dmaven.repo.local="+repository);
        var home=Environment.GetEnvironmentVariable("RATTLE_STUDIO_MAVEN_HOME")??Environment.GetEnvironmentVariable("MAVEN_HOME");
        // With a configured Maven home, invoke Apache Maven's classworlds launcher as separate Java arguments.
        // Java settings are explicit; project .mvn/jvm.config / wrapper extensions are not run through a shell.
        if(!string.IsNullOrWhiteSpace(home)&&Path.IsPathFullyQualified(home)&&Directory.Exists(Path.Combine(home,"boot")))
        {
            var jars=Directory.GetFiles(Path.Combine(home,"boot"),"plexus-classworlds-*.jar");
            if(jars.Length==1&&File.Exists(Path.Combine(home,"bin","m2.conf")))
            {
                var java=new List<string>{"-Dfile.encoding=UTF-8","-classpath",jars[0],
                    "-Dclassworlds.conf="+Path.Combine(home,"bin","m2.conf"),"-Dmaven.home="+home,
                    "-Dmaven.multiModuleProjectDirectory="+workspace,"org.codehaus.plexus.classworlds.launcher.Launcher"};
                java.AddRange(args);
                return new("java",java,workspace,timeout,128000);
            }
        }
        // On Unix a normal mvn executable may be on PATH; on Windows use a configured Maven home.
        return new("mvn",args,workspace,timeout,128000);
    }

    public TestAssessment Assess(ProcessResult result)
    {
        if(result.Outcome==RunOutcome.StartFailed)return new(TestStatus.Blocked);
        if(result.Outcome==RunOutcome.Cancelled)return new(TestStatus.Cancelled);
        if(result.Outcome==RunOutcome.TimedOut)return new(TestStatus.TimedOut);
        if(result.OutputTruncated)return new(TestStatus.NoEvidence);
        var raw=result.StandardOutput+"\n"+result.StandardError;
        var text=Regex.Replace(raw,@"\x1B\[[0-?]*[ -/]*[@-~]","",RegexOptions.CultureInvariant,TimeSpan.FromSeconds(1));
        var match=Regex.Matches(text,@"^\[(?:INFO|ERROR|WARNING)\]\s+Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)\s*$",RegexOptions.Multiline|RegexOptions.CultureInvariant,TimeSpan.FromSeconds(1));
        if(match.Count!=1)
        {
            if(result.ProcessSucceeded&&match.Count==0&&text.Contains("No tests to run.",StringComparison.Ordinal))
                return new(TestStatus.NoEvidence,0,0,0,0);
            return new(result.ProcessSucceeded?TestStatus.NoEvidence:TestStatus.Blocked);
        }
        if(!int.TryParse(match[0].Groups[1].Value,out var total)||
           !int.TryParse(match[0].Groups[2].Value,out var failures)||
           !int.TryParse(match[0].Groups[3].Value,out var errors)||
           !int.TryParse(match[0].Groups[4].Value,out var skipped)||(long)failures+errors+skipped>total)
            return new(TestStatus.NoEvidence);
        var failed=failures+errors;var passed=total-failed-skipped;
        return new(total==0?TestStatus.NoEvidence:failed>0?TestStatus.Failed:
            !result.ProcessSucceeded?TestStatus.Blocked:skipped>0?TestStatus.Incomplete:TestStatus.Passed,
            total,passed,failed,skipped);
    }
}
