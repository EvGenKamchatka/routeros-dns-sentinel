:global dnsSentinelPreflight do={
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
  :if (($expectedArchitecture != "arm") and ($expectedArchitecture != "arm64") and ($expectedArchitecture != "x86")) do={ :error "unsupported architecture" }
  :if (($expectedArchitecture = "arm") and ($originalUseDoh~"dns.quad9.net")) do={ :error "Quad9 DoH requires HTTP/2 and is forbidden on 32-bit ARM" }
  :if ([/system device-mode get scheduler] != yes) do={ :error "scheduler is disabled by device-mode" }
  :if ([/system device-mode get fetch] != yes) do={ :error "fetch is disabled by device-mode" }
  :if ([/system ntp client get enabled] != yes) do={ :error "NTP is disabled" }
  :if ([/system ntp client get status] != "synchronized") do={ :error "NTP is not synchronized" }
  :if ([:tostr [/ip dns get servers]] != [:tostr [:toarray $originalServers]]) do={ :error "originalServers does not match the router" }
  :if ([/ip dns get use-doh-server] != $originalUseDoh) do={ :error "originalUseDoh does not match the router" }
  :if ([/ip dns get verify-doh-cert] != $originalVerifyDoh) do={ :error "originalVerifyDoh does not match the router" }

  :local launchers [/system scheduler find where name=$existingWatchdogName]
  :if ([:len $launchers] != 1) do={ :error "expected exactly one existing watchdog scheduler" }
  :local launcherId [:pick $launchers 0]
  :if ([/system scheduler get $launcherId disabled] != $originalWatchdogDisabled) do={ :error "originalWatchdogDisabled does not match the router" }
  :if ([:len [/system scheduler find where name="dns-sentinel"]] != 0) do={ :error "dns-sentinel scheduler already exists; inspect before retry" }
  :if ([:len [/system script find where name="dns-sentinel"]] != 0) do={ :error "dns-sentinel script already exists; inspect before retry" }
  :if ([:len [/ip dns static find where comment=$testTag]] != 0) do={ :error "testTag already exists; inspect before retry" }

  :local googleRecords [/ip dns static find where name="dns.google"]
  :if ([:len $googleRecords] > 1) do={ :error "multiple dns.google records require review" }
  :if ([:len $googleRecords] = 1) do={
    :if ([/ip dns static get [:pick $googleRecords 0] address] != "8.8.8.8") do={ :error "unexpected dns.google address" }
  }
  :local cloudflareRecords [/ip dns static find where name="cloudflare-dns.com"]
  :if ([:len $cloudflareRecords] > 2) do={ :error "multiple cloudflare-dns.com records require review" }
  :if ([:len $cloudflareRecords] >= 1) do={
    :local firstCloudflareAddress [/ip dns static get [:pick $cloudflareRecords 0] address]
    :if (($firstCloudflareAddress != "1.1.1.1") and ($firstCloudflareAddress != "1.0.0.1")) do={ :error "unexpected cloudflare-dns.com address" }
  }
  :if ([:len $cloudflareRecords] = 2) do={
    :local secondCloudflareAddress [/ip dns static get [:pick $cloudflareRecords 1] address]
    :if (($secondCloudflareAddress != "1.1.1.1") and ($secondCloudflareAddress != "1.0.0.1")) do={ :error "unexpected second cloudflare-dns.com address" }
  }

  :local caScripts [/system script find where name="doh-ca-update"]
  :local caSchedulers [/system scheduler find where name="doh-ca-update"]
  :if ($originalCaUpdatePresent) do={
    :if ([:len $caScripts] != 1) do={ :error "original CA script is missing" }
    :if ([:len $caSchedulers] != 1) do={ :error "original CA scheduler is missing or duplicated" }
    :if ([/system scheduler get [:pick $caSchedulers 0] disabled] != no) do={ :error "original CA scheduler is disabled" }
  } else={
    :if (([:len $caScripts] != 0) or ([:len $caSchedulers] != 0)) do={ :error "originalCaUpdatePresent=no conflicts with the router" }
  }
  :log info ("dns-sentinel preflight: checks passed; FWD/static records=" . [:len [/ip dns static find]])
}
