# The runner image: the harness and what it needs, built once per release
# and named by digest. Built from the repository's root:
#
#     docker build -f runner/Dockerfile -t cat-core-runner .
FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /usr/local/bin/uv
WORKDIR /src
COPY . .
# The packages are the ones the repository's lock names, which the tests ran with.
RUN uv venv /opt/cat-core \
 && uv export --frozen --no-dev --no-emit-workspace --package cat-core-runner --extra builder -o /tmp/locked.txt \
 && uv pip install --python /opt/cat-core/bin/python --no-cache --require-hashes -r /tmp/locked.txt \
 && uv pip install --python /opt/cat-core/bin/python --no-cache --no-deps ./contracts ./model ./runner

FROM python:3.12-slim
# What a product is built and run with beside Python: Node.js, and a browser with no window
# (Chromium, driven from Python by Playwright), so that a page is tested as a page and not by a
# stand-in for one. Playwright is the image's own Python's, apart from the harness's packages; a
# workshop's environment is made to see it. And the user a builder's commands are run as, who
# owns one directory and nothing else (`workshop.py`).
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/browsers
RUN apt-get update \
 && apt-get install -y --no-install-recommends nodejs libatomic1 \
 && pip install --no-cache-dir --root-user-action=ignore playwright==1.65.2 \
 && playwright install --with-deps --only-shell chromium \
 && chmod -R a+rX /opt/browsers \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 10001 --user-group --home-dir /work --create-home --shell /bin/sh builder
COPY --from=build /opt/cat-core /opt/cat-core
ENV PATH=/opt/cat-core/bin:$PATH
RUN cat-runner --help > /dev/null && cat-validate --help > /dev/null \
 && python -c "import deepagents, langchain_openai" && node --version > /dev/null \
 && /usr/local/bin/python -c "import playwright" && ls /opt/browsers > /dev/null
ENTRYPOINT ["cat-runner"]
