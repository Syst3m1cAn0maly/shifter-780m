# docker buildx bake: the upstream image (Dockerfile), then the fork layer
# (docker/Dockerfile) on top of it. See docs/docker.md.

variable "TAGS" {
  default = "shifter-780m"
}

group "default" {
  targets = ["image"]
}

target "upstream" {
  context    = "."
  dockerfile = "Dockerfile"
  platforms  = ["linux/amd64"]
  output     = ["type=cacheonly"]
}

target "image" {
  context    = "."
  dockerfile = "docker/Dockerfile"
  contexts   = { shifter-780m-upstream = "target:upstream" }
  platforms  = ["linux/amd64"]
  tags       = split(",", TAGS)
}
