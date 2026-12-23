#!/usr/bin/env bash
# Build the client and put it in the site bucket, then tell CloudFront to fetch the new pages.
# Usage: scripts/upload_client.sh <aws profile>   (run from anywhere; reads the bucket from Terraform's outputs)
set -euo pipefail
profile="${1:?usage: upload_client.sh <aws profile>}"
here="$(cd "$(dirname "$0")/.." && pwd)"
cd "$here/envs/prod"
bucket="$(terraform output -raw site_bucket)"
dist="$(terraform output -raw distribution_id)"
cd "$here/../Client"
npm run build
build="$here/../Client/build"
# Files with a hash in their name never change: cache them for a year. Everything else: check each time.
aws s3 sync "$build/_app/immutable" "s3://$bucket/_app/immutable" --profile "$profile" --delete \
    --cache-control "public,max-age=31536000,immutable"
aws s3 sync "$build" "s3://$bucket" --profile "$profile" --delete --exclude "_app/immutable/*" \
    --cache-control "no-cache"
aws cloudfront create-invalidation --profile "$profile" --distribution-id "$dist" --paths "/*" >/dev/null
echo "Uploaded to $bucket; CloudFront is refreshing (a minute or two)."
