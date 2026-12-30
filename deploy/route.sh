#!/usr/bin/env bash
# Merge only PaperVault's entries into the shared Traefik file provider.
set -euo pipefail
ip=$(kubectl -n papervault get svc papervault-caddy -o jsonpath='{.spec.clusterIP}')
test -n "$ip"
kubectl -n default get cm traefik-turn-kor1 -o json |
jq --arg ip "$ip" --arg mode "${1:-install}" '
  (.data["routes.json"] | fromjson |
    if $mode == "remove" then
      del(.tcp.routers.papervault, .tcp.services.papervault,
          .http.routers.papervault, .http.services.papervault)
    else
      .tcp.routers.papervault = {
        rule:"HostSNI(`papervault.top`) || HostSNI(`www.papervault.top`)",
        entryPoints:["websecure"], service:"papervault", tls:{passthrough:true}
      } |
      .tcp.services.papervault.loadBalancer.servers = [{address:($ip + ":443")}] |
      .http.routers.papervault = {
        rule:"Host(`papervault.top`) || Host(`www.papervault.top`)",
        priority:1000, entryPoints:["web"], service:"papervault"
      } |
      .http.services.papervault.loadBalancer.servers = [{url:("http://" + $ip)}]
    end | tojson) as $new |
  [{op:"test", path:"/data/routes.json", value:.data["routes.json"]},
   {op:"replace", path:"/data/routes.json", value:$new}]' |
kubectl -n default patch cm traefik-turn-kor1 --type=json --patch-file=/dev/stdin
