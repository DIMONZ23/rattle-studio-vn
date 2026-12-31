using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Serialization;
using RattleStudio.Core;

if(args.Length>0&&args[0]=="--cli")return await EvidenceCli.RunAsync(args[1..]);

var workspaceRoot = Environment.GetEnvironmentVariable("RATTLE_STUDIO_WORKSPACE_ROOT")
    ?? throw new InvalidOperationException("Set RATTLE_STUDIO_WORKSPACE_ROOT to a dedicated existing trusted directory.");
var catalog = new WorkspaceCatalog(workspaceRoot);
var portValue = Environment.GetEnvironmentVariable("RATTLE_STUDIO_PORT") ?? "7215";
if (!int.TryParse(portValue, out var port) || port < 1024 || port > 65535)
    throw new InvalidOperationException("RATTLE_STUDIO_PORT must be between 1024 and 65535.");
var timeoutValue=Environment.GetEnvironmentVariable("RATTLE_STUDIO_TEST_TIMEOUT_SECONDS")??"120";
if(!int.TryParse(timeoutValue,out var timeoutSeconds)||timeoutSeconds<30||timeoutSeconds>1800)
    throw new InvalidOperationException("RATTLE_STUDIO_TEST_TIMEOUT_SECONDS must be between 30 and 1800.");
var builder = WebApplication.CreateBuilder(new WebApplicationOptions { Args = args, ContentRootPath = AppContext.BaseDirectory });
builder.WebHost.ConfigureKestrel(options => options.Listen(IPAddress.Loopback, port));
builder.Services.ConfigureHttpJsonOptions(options => options.SerializerOptions.Converters.Add(new JsonStringEnumConverter()));
builder.Services.AddSingleton(catalog);
builder.Services.AddSingleton<WorkspaceEditor>();
builder.Services.AddSingleton<FrameworkAdapters>();
builder.Services.AddSingleton(new AnTTOptions(Environment.GetEnvironmentVariable("RATTLE_STUDIO_ANTT_EXECUTABLE"),
    Environment.GetEnvironmentVariable("RATTLE_STUDIO_ANTT_WSL_DISTRO"), Environment.GetEnvironmentVariable("RATTLE_STUDIO_ANTT_WSL_USER")));
builder.Services.AddSingleton<AnTTProofEngine>();
builder.Services.AddSingleton(new RattleOptions(Environment.GetEnvironmentVariable("RATTLE_STUDIO_RATTLE_ROOT"),Environment.GetEnvironmentVariable("RATTLE_STUDIO_BAZEL_EXECUTABLE"),Environment.GetEnvironmentVariable("RATTLE_STUDIO_RATTLE_SHA256"),Environment.GetEnvironmentVariable("RATTLE_STUDIO_RATTLE_STAGE"),Environment.GetEnvironmentVariable("RATTLE_STUDIO_RATTLE_BAZEL_CACHE"),Environment.GetEnvironmentVariable("RATTLE_STUDIO_ANTT_WSL_DISTRO"),Environment.GetEnvironmentVariable("RATTLE_STUDIO_ANTT_WSL_USER")));
builder.Services.AddSingleton<RattleProofEngine>();
builder.Services.AddSingleton<FiniteConformanceEngine>();
builder.Services.AddSingleton<ContractEvidenceEngine>();
builder.Services.AddSingleton(sp => new JobScheduler(sp.GetRequiredService<WorkspaceCatalog>(),timeout:TimeSpan.FromSeconds(timeoutSeconds),historyStore:new JobHistoryStore(workspaceRoot)));
var app = builder.Build();
var token = Convert.ToHexString(RandomNumberGenerator.GetBytes(32));
var tokenBytes = Encoding.ASCII.GetBytes(token);
var acceptedOrigins = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { $"http://127.0.0.1:{port}", $"http://localhost:{port}" };

app.Use(async (context, next) => {
    // Bind to IPv4 loopback, reject non-loopback Host (DNS rebinding), reject foreign browser origins.
    var host = context.Request.Host;
    if (!(host.Host.Equals("localhost", StringComparison.OrdinalIgnoreCase) || host.Host == "127.0.0.1")
        || host.Port != port) { context.Response.StatusCode = 403; return; }
    if (context.Connection.RemoteIpAddress is not { } remote || !IPAddress.IsLoopback(remote))
        { context.Response.StatusCode = 403; return; }
    if (context.Request.Headers.TryGetValue("Origin", out var origin) &&
        (origin.Count != 1 || !acceptedOrigins.Contains(origin.ToString())))
        { context.Response.StatusCode = 403; return; }
    context.Response.Headers.CacheControl = "no-store";
    context.Response.Headers["X-Content-Type-Options"] = "nosniff";
    var path = context.Request.Path;
    if (path.StartsWithSegments("/api") && path != "/api/health" && path != "/api/session")
    {
        var supplied = context.Request.Headers["X-Rattle-Session"];
        if (supplied.Count != 1 || supplied[0] is not { } candidate ||
            candidate.Length != token.Length ||
            !CryptographicOperations.FixedTimeEquals(Encoding.ASCII.GetBytes(candidate),tokenBytes))
            { context.Response.StatusCode=401; return; }
    }
    await next();
});
app.UseDefaultFiles();
app.UseStaticFiles();
app.MapGet("/api/health", (JobScheduler scheduler) => Results.Ok(new { status="ready", formalVerification="unavailable", jobHistoryStorage=scheduler.HistoryAvailable?"persistent":"unavailable" }));
app.MapGet("/api/session", () => Results.Ok(new { token }));
app.MapGet("/api/adapters", (FrameworkAdapters registry) => Results.Ok(registry.SupportedIds.Select(id=>new{id,kind="test"})));
app.MapGet("/api/workspaces", () => {
    var names = new List<string>();
    foreach(var path in Directory.EnumerateDirectories(workspaceRoot))
    {
        var name=Path.GetFileName(path);
        if(name.StartsWith('.'))continue;
        try { catalog.Resolve(name); names.Add(name); }
        catch(ArgumentException) { /* skip invalid/linked dirs */ }
        catch(DirectoryNotFoundException) { /* changed concurrently */ }
    }
    return Results.Ok(names.OrderBy(x=>x,StringComparer.Ordinal));
});
app.MapGet("/api/jobs",(JobScheduler scheduler)=>Results.Ok(scheduler.List()));
app.MapGet("/api/jobs/{id:guid}",(Guid id,JobScheduler scheduler)=>
    scheduler.Get(id) is { } job ? Results.Ok(job) : Results.NotFound());
app.MapPost("/api/jobs",(SubmitJob input,JobScheduler scheduler)=>{
    if (string.IsNullOrWhiteSpace(input.Workspace) || string.IsNullOrWhiteSpace(input.AdapterId))
        return Results.BadRequest(new{error="workspace and adapterId are required"});
    try {
        var job=scheduler.Submit(input.Workspace,input.AdapterId);
        return job is null ? Results.Json(new{error="queue is full or stopping"},statusCode:429)
            : Results.Accepted($"/api/jobs/{job.Id}",job);
    }
    catch (ArgumentException) { return Results.BadRequest(new{error="Invalid workspace or adapter"}); }
    catch (DirectoryNotFoundException) { return Results.BadRequest(new{error="Workspace not found"}); }
});
app.MapPost("/api/jobs/{id:guid}/cancel",(Guid id,JobScheduler scheduler)=>{
    if(scheduler.Get(id) is null)return Results.NotFound();
    return scheduler.Cancel(id)?Results.Accepted($"/api/jobs/{id}"):Results.Conflict(new{error="Job is already finished"});
});
app.MapGet("/api/engine", async (AnTTProofEngine engine,RattleProofEngine rattle,CancellationToken ct) => { var a=await engine.ProbeAsync(ct); var r=await rattle.ProbeAsync(ct);return Results.Ok(a with {RattleCompilerReady=r.Ready}); });
app.MapGet("/api/rattle/engine",async(RattleProofEngine engine,CancellationToken ct)=>Results.Ok(await engine.ProbeAsync(ct)));
app.MapGet("/api/rattle/source", (string workspace,RattleProofEngine engine) =>
    EditorResult(() => Results.Ok(engine.InspectSource(workspace))));
app.MapPost("/api/proofs/rattle", async (RattleRequest input,RattleProofEngine engine,CancellationToken ct)=>{
    if(string.IsNullOrWhiteSpace(input.Workspace))return Results.BadRequest(new {error="workspace required"});
    try {
        var result=await engine.CheckAsync(input.Workspace,ct);
        return result.Status==RattleProofStatus.Busy?Results.Json(result,statusCode:429):Results.Ok(result);
    }
    catch(ArgumentException){return Results.BadRequest(new {error="Invalid or unsupported Rattle library source; use UTF-8 LF."});}
    catch(DirectoryNotFoundException){return Results.BadRequest(new {error="Workspace not found"});}
    catch(FileNotFoundException){return Results.BadRequest(new {error="src/lib.rt required"});}
    catch(IOException){return Results.Json(new {error="Source access failed"},statusCode:503);}
    catch(UnauthorizedAccessException){return Results.StatusCode(403);}
});

app.MapGet("/api/conformance/source", (string workspace,string language,string? contract,FiniteConformanceEngine engine)=>
    EditorResult(()=>{_=FiniteConformanceEngine.NormalizeContract(contract);return Results.Ok(engine.InspectSource(workspace,language));}));
app.MapPost("/api/conformance/check",async(ConformanceRequest input,FiniteConformanceEngine engine,CancellationToken ct)=>{
    try {
        var result=await engine.CheckAsync(input.Workspace,input.Language,ct,input.Contract);
        return result.Status==ConformanceStatus.Busy?Results.Json(result,statusCode:429):Results.Ok(result);
    }
    catch(ArgumentException){return Results.BadRequest(new{error="Invalid conformance workspace or language"});}
    catch(FileNotFoundException){return Results.NotFound(new{error="Implementation file not found"});}
    catch(DirectoryNotFoundException){return Results.NotFound(new{error="Workspace not found"});}
    catch(IOException){return Results.Json(new{error="Source access failed"},statusCode:503);}
    catch(UnauthorizedAccessException){return Results.StatusCode(403);}
});
app.MapGet("/api/contracts/source",(string workspace,string language,string? contract,ContractEvidenceEngine engine)=>
    EditorResult(()=>Results.Ok(engine.Inspect(workspace,language,contract))));
app.MapPost("/api/contracts/check",async(ContractEvidenceRequest input,ContractEvidenceEngine engine,CancellationToken ct)=>{
    try{
        var result=await engine.CheckAsync(input.Workspace,input.Language,input.ExpectedEvidenceId,ct,input.Contract);
        return result.Status==ContractRunStatus.Busy?Results.Json(result,statusCode:429):Results.Ok(result);
    }
    catch(ArgumentException){return Results.BadRequest(new{error="Invalid contract workspace, language or evidence ID"});}
    catch(FileNotFoundException){return Results.NotFound(new{error="Required model or implementation missing"});}
    catch(DirectoryNotFoundException){return Results.NotFound(new{error="Workspace not found"});}
    catch(IOException){return Results.Json(new{error="Source access failed"},statusCode:503);}
    catch(UnauthorizedAccessException){return Results.StatusCode(403);}
});
app.MapPost("/api/contracts/batch",async(ContractBatchRequest input,ContractEvidenceEngine engine,CancellationToken ct)=>{
    try{
        var result=await engine.CheckBatchAsync(input.Workspace,ct,input.Contract);
        return result.Status==ContractRunStatus.Busy?Results.Json(result,statusCode:429):Results.Ok(result);
    }
    catch(ArgumentException){return Results.BadRequest(new{error="Invalid contract workspace or contract"});}
    catch(FileNotFoundException){return Results.NotFound(new{error="Required model or implementation missing"});}
    catch(DirectoryNotFoundException){return Results.NotFound(new{error="Workspace not found"});}
    catch(IOException){return Results.Json(new{error="Source access failed"},statusCode:503);}
    catch(UnauthorizedAccessException){return Results.StatusCode(403);}
});
// Raw bytes: do not parse/re-serialize in the browser before strict duplicate-key checks.
app.MapPost("/api/contracts/portable-inspect",async(HttpContext context,CancellationToken ct)=>{
    if(context.Request.ContentLength>PortableEvidence.MaxBytes)return Results.StatusCode(413);
    using var timeout=CancellationTokenSource.CreateLinkedTokenSource(ct);
    timeout.CancelAfter(TimeSpan.FromSeconds(5));
    using var output=new MemoryStream();
    var buffer=new byte[4096];
    try{
        int count;
        while((count=await context.Request.Body.ReadAsync(buffer,timeout.Token))!=0){
            if(output.Length+count>PortableEvidence.MaxBytes)return Results.StatusCode(413);
            output.Write(buffer,0,count);
        }
        var inspected=PortableEvidence.Inspect(output.ToArray());
        return inspected is null?Results.BadRequest(new{error="Invalid portable evidence"}):Results.Ok(inspected);
    }
    catch(OperationCanceledException){return Results.StatusCode(408);}
    catch(IOException){return Results.BadRequest(new{error="Invalid portable evidence"});}
});
app.MapPost("/api/proofs/check", async (ProofRequest input, AnTTProofEngine engine, CancellationToken ct) => {
    if (string.IsNullOrWhiteSpace(input.Workspace) || string.IsNullOrWhiteSpace(input.File)) return Results.BadRequest(new { error="workspace and file are required" });
    try {
        var result=await engine.CheckAsync(input.Workspace, input.File, ct);
        return result.Assessment.Status==ProofStatus.Busy ? Results.Json(result,statusCode:429) : Results.Ok(result);
    }
    catch (ArgumentException) { return Results.BadRequest(new { error="Invalid workspace or proof file" }); }
    catch (DirectoryNotFoundException) { return Results.BadRequest(new { error="Workspace not found" }); }
    catch (FileNotFoundException) { return Results.BadRequest(new { error="Proof file not found" }); }
});
app.MapPost("/api/editor/project", (CreateProject input, WorkspaceEditor editor) => EditorResult(() => Results.Json(new {name=editor.CreateProject(input.Name,input.Template)},statusCode:201)));
app.MapGet("/api/editor/files", (string workspace, WorkspaceEditor editor) =>
    EditorResult(() => Results.Ok(editor.List(workspace))));
app.MapGet("/api/editor/file", (string workspace, string path, WorkspaceEditor editor) =>
    EditorResult(() => Results.Ok(editor.Read(workspace, path))));
app.MapGet("/api/editor/history", (string workspace, string path, WorkspaceEditor editor) =>
    EditorResult(() => Results.Ok(editor.History(workspace, path))));
app.MapPut("/api/editor/file", (EditFile input, WorkspaceEditor editor) =>
    EditorResult(() => {
        if (string.IsNullOrWhiteSpace(input.Revision)) return Results.BadRequest(new {error="revision required"});
        try { return Results.Ok(editor.Save(input.Workspace,input.Path,input.Text,input.Revision,false)); }
        catch (FileNotFoundException) { return Results.Conflict(new {error="file changed or removed"}); }
        catch (DirectoryNotFoundException) { return Results.Conflict(new {error="file changed or removed"}); }
    }));
app.MapPost("/api/editor/file", (EditFile input, WorkspaceEditor editor) =>
    EditorResult(() => Results.Json(editor.Save(input.Workspace,input.Path,input.Text,input.Revision,true),statusCode:201)));

await app.RunAsync();
return 0;
static IResult EditorResult(Func<IResult> action)
{
    try { return action(); }
    catch (WorkspaceConflictException) { return Results.Conflict(new {error="file changed on disk"}); }
    catch (ArgumentException) { return Results.BadRequest(new {error="invalid or unsupported file"}); }
    catch (FileNotFoundException) { return Results.NotFound(new {error="file not found"}); }
    catch (DirectoryNotFoundException) { return Results.NotFound(new {error="workspace or folder not found"}); }
    catch (UnauthorizedAccessException) { return Results.StatusCode(403); }
    catch (IOException) { return Results.Json(new {error="file access failed"},statusCode:503); }
    catch (System.Text.Json.JsonException) { return Results.Json(new {error="history unavailable"},statusCode:503); }
}

internal sealed record CreateProject(string Name,string? Template=null);
internal sealed record EditFile(string Workspace, string Path, string Text, string? Revision);


internal sealed record SubmitJob(string Workspace, string AdapterId);
internal sealed record ProofRequest(string Workspace, string File);
internal sealed record RattleRequest(string Workspace);

internal sealed record ConformanceRequest(string Workspace,string Language,string? Contract=null);

internal sealed record ContractEvidenceRequest(string Workspace,string Language,string? ExpectedEvidenceId=null,string? Contract=null);

internal sealed record ContractBatchRequest(string Workspace,string? Contract=null);
