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

# Node.js with npm, as its own project builds them, named by digest.
FROM node:24.22.3-bookworm-slim@sha256:873f586f3794f52281bd039bf02c048a0be08fde619338f9941bad1eb6b34530 AS node

FROM python:3.12-slim
# What a product is built and run with beside Python: Node.js with npm, and a browser with no window
# (Chromium, driven from Python by Playwright), so that a page is tested as a page and not by a
# stand-in for one. Playwright is the image's own Python's, apart from the harness's packages; a
# workshop's environment is made to see it.
#
# And the user a builder's commands are run as, **with `sudo` and no password**. Python and Node
# packages were a quick minimum and were read back as the limit (the operator, 2026-12-15: "Adding
# the npm and python was meant to give a quick minimum, it was not meant to be the limit"); a dataset
# that needs R, a BLAS or a system library is work the run must be able to do. The container is the
# boundary, not the user: it is one run's, on a machine made for that run and deleted after it, and
# what an agent could reach by being root here is the model's key, which is money and the keeper of
# the spending's to bound, and a token for this one repository, whose one real abuse -- rewriting the
# history so that a later push of the acceptance tests looks like the first -- is closed by the
# blackboard keeping that commit when the harness reports it (`rules/blackboard.py`, plan 25.1).
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/browsers
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
 && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
 && apt-get update \
 && apt-get install -y --no-install-recommends libatomic1 sudo \
 && pip install --no-cache-dir --root-user-action=ignore playwright==1.65.2 \
 && playwright install --with-deps --only-shell chromium \
 && chmod -R a+rX /opt/browsers \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 10001 --user-group --home-dir /work --create-home --shell /bin/sh builder \
 && printf 'builder ALL=(ALL) NOPASSWD: ALL\n' > /etc/sudoers.d/builder \
 && chmod 0440 /etc/sudoers.d/builder \
 && visudo -cf /etc/sudoers.d/builder
COPY --from=build /opt/cat-core /opt/cat-core
ENV PATH=/opt/cat-core/bin:$PATH
RUN cat-runner --help > /dev/null && cat-validate --help > /dev/null \
 && python -c "import deepagents, langchain_openai" && node --version > /dev/null && npm --version > /dev/null \
 && /usr/local/bin/python -c "import playwright" && ls /opt/browsers > /dev/null
ENTRYPOINT ["cat-runner"]
