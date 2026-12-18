#!/bin/bash
set -euo pipefail

case "${1:-}" in
  list)
    gh api graphql --paginate \
      -f owner="${GITHUB_REPOSITORY%/*}" \
      -f name="${GITHUB_REPOSITORY#*/}" \
      -F number="${2:?usage: $0 list <pr-number>}" \
      -f query='
        query($owner: String!, $name: String!, $number: Int!, $endCursor: String) {
          repository(owner: $owner, name: $name) {
            pullRequest(number: $number) {
              reviewThreads(first: 100, after: $endCursor) {
                pageInfo { hasNextPage endCursor }
                nodes {
                  id
                  isResolved
                  isOutdated
                  path
                  line
                  comments(first: 20) { nodes { author { login } body } }
                }
              }
            }
          }
        }' \
      --jq '.data.repository.pullRequest.reviewThreads.nodes[]
        | {id, isResolved, path, line, isOutdated, comments: [.comments.nodes[] | {author: .author.login, body}]}'
    ;;
  resolve)
    pr="${2:?usage: $0 resolve <pr-number> <thread-id>}"
    id="${3:?usage: $0 resolve <pr-number> <thread-id>}"
    owner=$(gh api graphql -f id="$id" -f query='
      query($id: ID!) { node(id: $id) { ... on PullRequestReviewThread {
        pullRequest { number } comments(first: 1) { nodes { author { login } } } } } }' \
      --jq '.data.node | "\(.pullRequest.number) \(.comments.nodes[0].author.login)"')
    if [ "${owner% *}" != "$pr" ]; then
      echo "thread $id is not on PR #$pr" >&2
      exit 1
    fi
    if [ "${owner#* }" != "github-actions" ]; then
      echo "thread $id was not started by github-actions" >&2
      exit 1
    fi
    gh api graphql -f id="$id" -f query='
      mutation($id: ID!) {
        resolveReviewThread(input: {threadId: $id}) { thread { isResolved } }
      }'
    ;;
  *)
    echo "usage: $0 list <pr-number> | resolve <pr-number> <thread-id>" >&2
    exit 2
    ;;
esac
