:do {
  /file remove [find name="cacert.pem"]
} on-error={}
:do {
  /tool fetch url="https://curl.se/ca/cacert.pem" dst-path="cacert.pem" check-certificate=yes
  :delay 3s
  /certificate import file-name="cacert.pem"
  :log info "doh-ca-update: Mozilla CA bundle imported"
} on-error={
  :log error "doh-ca-update: update failed"
}
:do {
  /file remove [find name="cacert.pem"]
} on-error={}
