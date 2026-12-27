from skein import File, Result, then, when


@when("{count:int} loaves are baked", outputs={"list": File})
def bake(ctx, count):
    """Bake, and write one line for each loaf."""
    path = ctx.workdir / "loaves.txt"
    path.write_text("loaf\n" * count)
    return Result(0, outputs={"list": File(path)})


@then("the bill for {loaves:file} is written", outputs={"total": int})
def bill(ctx, loaves):
    """Count the loaves."""
    return Result(0, outputs={"total": 3 * len(loaves.read_text().splitlines())})
