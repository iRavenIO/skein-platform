from skein import Result, when


@when(
    "a poem about {topic} is written",
    drivers={"model": ["complete"], "notes": ["add"]},
    outputs={"poem": str},
    env=["POEM_KEY:secret"],
)
def write(ctx, topic):
    """Ask the model, with a secret in the prompt, and keep a note."""
    poem = ctx.drivers.model.complete(f"{ctx.env['POEM_KEY']} a poem about {topic}")
    ctx.drivers.notes.add(poem)
    return Result(0, outputs={"poem": topic.upper()})
