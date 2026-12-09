# The runner image: the harness and what it needs, built once per release
# and named by digest. Built from the repository's root:
#
#     docker build -f runner/Dockerfile -t cat-core-runner .
FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /usr/local/bin/uv
WORKDIR /src
COPY contracts contracts
COPY model model
COPY runner runner
RUN uv venv /opt/cat-core \
 && uv pip install --python /opt/cat-core/bin/python --no-cache ./contracts ./model ./runner

FROM python:3.12-slim
COPY --from=build /opt/cat-core /opt/cat-core
ENV PATH=/opt/cat-core/bin:$PATH
RUN cat-runner --help > /dev/null && cat-validate --help > /dev/null
ENTRYPOINT ["cat-runner"]
