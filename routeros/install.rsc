:global expectedIdentity
:global expectedVersion
:global expectedArchitecture
:global originalWatchdogDisabled
:global originalCaUpdatePresent
:global existingWatchdogName
:global testTag

[$dnsSentinelPreflight]
:local launcherId [:pick [/system scheduler find where name=$existingWatchdogName] 0]
:do {
  /system scheduler set $launcherId disabled=yes

  :if ([:len [/ip dns static find where name="dns.google"]] = 0) do={
    /ip dns static add name="dns.google" type=A address=8.8.8.8 comment=$testTag
  }
  :if ([:len [/ip dns static find where name="cloudflare-dns.com"]] = 0) do={
    /ip dns static add name="cloudflare-dns.com" type=A address=1.1.1.1 comment=$testTag
  }

  :if (!$originalCaUpdatePresent) do={
    /system script add name="doh-ca-update" source=[/file get ca-update.rsc contents]
    /system scheduler add name="doh-ca-update" start-time=04:17:00 interval=1w on-event="/system script run doh-ca-update"
  }

  /system script add name="dns-sentinel" source=[/file get dns-sentinel.rsc contents]
  /system scheduler add name="dns-sentinel" start-time=00:00:00 interval=1m on-event="/system script run dns-sentinel"
  /ip dns set use-doh-server="https://dns.google/dns-query" verify-doh-cert=yes
  :if ([/ip dns get use-doh-server] != "https://dns.google/dns-query") do={ :error "Google DoH readback failed" }

  :if ([:len [/system scheduler find where name="dns-sentinel"]] != 1) do={ :error "dns-sentinel scheduler readback failed" }
  :if ([/system scheduler get $launcherId disabled] != yes) do={ :error "previous watchdog was not disabled" }
  :log warning "dns-sentinel: installed; previous watchdog is disabled; inspect fresh DNS answers"
} on-error={
  /system scheduler set $launcherId disabled=$originalWatchdogDisabled
  :log error "dns-sentinel: install failed; previous watchdog state restored; inspect partial state before retry"
  :error "install failed; inspect partial state before retry"
}
