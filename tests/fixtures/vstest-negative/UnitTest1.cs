using Xunit;

namespace RattleStudio.VSTest.Negative;
public sealed class TestFixture
{
    // Intentionally false assertion, used only to prove that the adapter reports FAIL.
    [Fact]
    public void ExpectedFailure() => Assert.Equal(5, 2 + 2);
}
