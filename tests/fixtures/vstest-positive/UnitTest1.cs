using Xunit;

namespace RattleStudio.VSTest.Positive;
public sealed class TestFixture
{
    [Fact]
    public void ValidArithmetic() => Assert.Equal(4, 2 + 2);
}
