:global expectedIdentity
:global expectedVersion
:global expectedArchitecture
:global originalServers
:global originalUseDoh
:global originalVerifyDoh
:global originalWatchdogDisabled
:global originalCaUpdatePresent
:global existingWatchdogName
:global testTag

:if ([/system identity get name] != $expectedIdentity) do={ :error "unexpected router identity" }
:if ([/system resource get version] != $expectedVersion) do={ :error "unexpected RouterOS version" }
:if ([/system resource get architecture-name] != $expectedArchitecture) do={ :error "unexpected architecture" }
:local activeDoh [/ip dns get use-doh-server]
:if (($activeDoh != "") and ($activeDoh != "https://dns.google/dns-query") and ($activeDoh != "https://cloudflare-dns.com/dns-query")) do={
  :error "unknown active DoH; inspect partial state before retry"
}
:local activeServers [:tostr [/ip dns get servers]]
:if (($activeDoh = "") and ($activeServers != "1.1.1.1") and ($activeServers != "9.9.9.9") and ($activeServers != "77.88.8.8;77.88.8.1") and ($activeServers != [:tostr [:toarray $originalServers]])) do={
  :error "unknown plain DNS state; inspect partial state before retry"
}
:if ([:len [/ip dns static find where comment=$testTag]] > 2) do={ :error "too many testTag records; inspect partial state before retry" }
:if ([:len [/system scheduler find where name="dns-sentinel"]] > 1) do={ :error "duplicate dns-sentinel schedulers; inspect partial state before retry" }
:if ([:len [/system script find where name="dns-sentinel"]] > 1) do={ :error "duplicate dns-sentinel scripts; inspect partial state before retry" }
:local launchers [/system scheduler find where name=$existingWatchdogName]
:if ([:len $launchers] != 1) do={ :error "expected exactly one previous watchdog scheduler" }
:local launcherId [:pick $launchers 0]

:do {
  :local sentinelSchedulers [/system scheduler find where name="dns-sentinel"]
  :if ([:len $sentinelSchedulers] = 1) do={ /system scheduler remove [:pick $sentinelSchedulers 0] }
  :local sentinelScripts [/system script find where name="dns-sentinel"]
  :if ([:len $sentinelScripts] = 1) do={ /system script remove [:pick $sentinelScripts 0] }
  :do { /file remove [find name="dns-sentinel.rsc"] } on-error={}

  /ip dns set use-doh-server=$originalUseDoh servers=$originalServers verify-doh-cert=$originalVerifyDoh
  :foreach record in=[/ip dns static find where comment=$testTag] do={ /ip dns static remove $record }

  :if (!$originalCaUpdatePresent) do={
    :local caSchedulers [/system scheduler find where name="doh-ca-update"]
    :if ([:len $caSchedulers] = 1) do={ /system scheduler remove [:pick $caSchedulers 0] }
    :local caScripts [/system script find where name="doh-ca-update"]
    :if ([:len $caScripts] = 1) do={ /system script remove [:pick $caScripts 0] }
  }
  /system scheduler set $launcherId disabled=$originalWatchdogDisabled

  :if ([/ip dns get use-doh-server] != $originalUseDoh) do={ :error "original DoH readback failed" }
  :if ([:tostr [/ip dns get servers]] != [:tostr [:toarray $originalServers]]) do={ :error "original servers readback failed" }
  :if ([/ip dns get verify-doh-cert] != $originalVerifyDoh) do={ :error "original certificate verification readback failed" }
  :if ([:len [/ip dns static find where comment=$testTag]] != 0) do={ :error "testTag records remain after rollback" }
  :if ([/system scheduler get $launcherId disabled] != $originalWatchdogDisabled) do={ :error "previous watchdog state was not restored" }
  :log warning "dns-sentinel: rollback restored original DNS and previous watchdog state"
} on-error={
  :log error "dns-sentinel: rollback failed; inspect partial state before retry"
  :error "rollback failed; inspect partial state before retry"
}
