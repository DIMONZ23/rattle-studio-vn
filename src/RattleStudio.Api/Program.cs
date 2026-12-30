using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Serialization;
using RattleStudio.Core;

var workspaceRoot = Environment.GetEnvironmentVariable("RATTLE_STUDIO_WORKSPACE_ROOT")
    ?? throw new InvalidOperationException("Set RATTLE_STUDIO_WORKSPACE_ROOT to a dedicated existing trusted directory.");
var catalog = new WorkspaceCatalog(workspaceRoot);
var portValue = Environment.GetEnvironmentVariable("RATTLE_STUDIO_PORT") ?? "7215";
if (!int.TryParse(portValue, out var port) || port < 1024 || port > 65535)
    throw new InvalidOperationException("RATTLE_STUDIO_PORT must be between 1024 and 65535.");
var builder = WebApplication.CreateBuilder(new WebApplicationOptions { Args = args, ContentRootPath = AppContext.BaseDirectory });
builder.WebHost.ConfigureKestrel(options => options.Listen(IPAddress.Loopback, port));
builder.Services.ConfigureHttpJsonOptions(options => options.SerializerOptions.Converters.Add(new JsonStringEnumConverter()));
builder.Services.AddSingleton(catalog);
builder.Services.AddSingleton<FrameworkAdapters>();
builder.Services.AddSingleton(new AnTTOptions(Environment.GetEnvironmentVariable("RATTLE_STUDIO_ANTT_EXECUTABLE"),
    Environment.GetEnvironmentVariable("RATTLE_STUDIO_ANTT_WSL_DISTRO"), Environment.GetEnvironmentVariable("RATTLE_STUDIO_ANTT_WSL_USER")));
builder.Services.AddSingleton<AnTTProofEngine>();
builder.Services.AddSingleton(sp => new JobScheduler(sp.GetRequiredService<WorkspaceCatalog>()));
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
app.MapGet("/api/health", () => Results.Ok(new { status="ready", formalVerification="unavailable" }));
app.MapGet("/api/session", () => Results.Ok(new { token }));
app.MapGet("/api/adapters", (FrameworkAdapters registry) => Results.Ok(registry.SupportedIds.Select(id=>new{id,kind="test"})));
app.MapGet("/api/workspaces", () => {
    var names = new List<string>();
    foreach(var path in Directory.EnumerateDirectories(workspaceRoot))
    {
        var name=Path.GetFileName(path);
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
app.MapGet("/api/engine", async (AnTTProofEngine engine, CancellationToken ct) => Results.Ok(await engine.ProbeAsync(ct)));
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
await app.RunAsync();

internal sealed record SubmitJob(string Workspace, string AdapterId);
internal sealed record ProofRequest(string Workspace, string File);
