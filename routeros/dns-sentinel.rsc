:global dnsSentinelProbeStatus
:global dnsSentinelProbeReason
:global dnsSentinelFailCount
:global dnsSentinelLastChange
:global dnsSentinelStableSince
:global dnsSentinelRetryDelay
:global dnsSentinelCloudflarePlainBlockedUntil

:global dnsSentinelProbe do={
  :global dnsSentinelProbeStatus
  :global dnsSentinelProbeReason
  :set dnsSentinelProbeStatus "TIMEOUT"
  :set dnsSentinelProbeReason "not checked"

  :if ([:len [/ip route find where dst-address="0.0.0.0/0" and routing-table="main" and active]] = 0) do={
    :set dnsSentinelProbeStatus "UPLINK"
    :set dnsSentinelProbeReason "no active main default route"
    :return ""  }
  :local ipReachable 0
  :if ([/ping 1.1.1.1 count=1] > 0) do={ :set ipReachable 1 }
  :if ($ipReachable = 0) do={
    :if ([/ping 9.9.9.9 count=1] > 0) do={ :set ipReachable 1 }
  }
  :local suffix [:rndstr length=12 from="abcdefghijklmnopqrstuvwxyz0123456789"]
  :local firstName ($suffix . ".8.8.8.8.nip.io")
  :local secondName ($suffix . ".1.1.1.1.sslip.io")
  :local missingName ("nonexistent-" . $suffix . ".example.com")
  :local tlsRecent no
  :if ([/ip dns get use-doh-server] != "") do={
    :local now [:totime ([/system clock get date] . " " . [/system clock get time])]
    :foreach event in=[/log print as-value where topics~"dns"] do={
      :local message ($event->"message")
      :local messageTime [:totime ($event->"time")]
      :if ((($message~"SSL") or ($message~"handshake") or ($message~"certificate")) and (($now - $messageTime) < 2m)) do={
        :set tlsRecent yes
      }
    }
  }

  :local firstAnswer ""
  :do { :set firstAnswer [:resolve $firstName] } on-error={ :set firstAnswer "ERROR" }
  :if ($firstAnswer = "ERROR") do={
    :if ($ipReachable = 0) do={
      :set dnsSentinelProbeStatus "UPLINK"
      :set dnsSentinelProbeReason "fresh DNS probe and IP probe failed"
    } else={
      :if ($tlsRecent) do={
        :set dnsSentinelProbeStatus "TLS"
        :set dnsSentinelProbeReason "DoH TLS or certificate error during fresh resolution"
      } else={
        :set dnsSentinelProbeStatus "TIMEOUT"
        :set dnsSentinelProbeReason "fresh NOERROR probe failed"
      }
    }
    :return ""  }
  :if ($firstAnswer != "8.8.8.8") do={
    :set dnsSentinelProbeStatus "SUBSTITUTED"
    :set dnsSentinelProbeReason "nip.io answer differs from embedded address"
    :return ""  }

  :local secondAnswer ""
  :do { :set secondAnswer [:resolve $secondName] } on-error={ :set secondAnswer "ERROR" }
  :if ($secondAnswer = "ERROR") do={
    :if ($tlsRecent) do={
      :set dnsSentinelProbeStatus "TLS"
      :set dnsSentinelProbeReason "second DoH TLS probe failed"
    } else={
      :set dnsSentinelProbeStatus "TIMEOUT"
      :set dnsSentinelProbeReason "independent fresh NOERROR probe failed"
    }
    :return ""  }
  :if ($secondAnswer != "1.1.1.1") do={
    :set dnsSentinelProbeStatus "SUBSTITUTED"
    :set dnsSentinelProbeReason "sslip.io answer differs from embedded address"
    :return ""  }

  :local missingAnswer ""
  :do { :set missingAnswer [:resolve $missingName] } on-error={ :set missingAnswer "NXDOMAIN" }
  :if ($missingAnswer != "NXDOMAIN") do={
    :set dnsSentinelProbeStatus "SUBSTITUTED"
    :set dnsSentinelProbeReason "nonexistent name returned an address"
    :return ""  }

  :set dnsSentinelProbeStatus "OK"
  :set dnsSentinelProbeReason "two fresh NOERROR answers and NXDOMAIN are correct"
}

:global dnsSentinelApplyStage do={
  :global dnsSentinelFailCount
  :global dnsSentinelLastChange
  :global dnsSentinelStableSince
  :local stage $1
  :if ($stage = "GOOGLE_DOH") do={
    /ip dns set use-doh-server="https://dns.google/dns-query" verify-doh-cert=yes
    :if ([/ip dns get use-doh-server] != "https://dns.google/dns-query") do={ :error "Google DoH readback failed" }
  } else={
    :if ($stage = "CLOUDFLARE_DOH") do={
      /ip dns set use-doh-server="https://cloudflare-dns.com/dns-query" verify-doh-cert=yes
      :if ([/ip dns get use-doh-server] != "https://cloudflare-dns.com/dns-query") do={ :error "Cloudflare DoH readback failed" }
    } else={
      :if ($stage = "PLAIN_CLOUDFLARE") do={
        /ip dns set use-doh-server="" servers="1.1.1.1"
        :if (([/ip dns get use-doh-server] != "") or ([:tostr [/ip dns get servers]] != "1.1.1.1")) do={ :error "Cloudflare plain readback failed" }
      } else={
        :if ($stage = "PLAIN_QUAD9") do={
          /ip dns set use-doh-server="" servers="9.9.9.9"
          :if (([/ip dns get use-doh-server] != "") or ([:tostr [/ip dns get servers]] != "9.9.9.9")) do={ :error "Quad9 plain readback failed" }
        } else={
          :if ($stage = "PLAIN_YANDEX") do={
            /ip dns set use-doh-server="" servers="77.88.8.8,77.88.8.1"
            :if (([/ip dns get use-doh-server] != "") or ([:tostr [/ip dns get servers]] != "77.88.8.8;77.88.8.1")) do={ :error "Yandex plain readback failed" }
          } else={
            :error "unknown DNS stage"
          }
        }
      }
    }
  }
  :set dnsSentinelFailCount 0
  :set dnsSentinelLastChange [/system resource get uptime]
  :set dnsSentinelStableSince [/system resource get uptime]
  :log warning ("dns-sentinel: active stage changed to " . $stage)
}

:global dnsSentinelMain do={
  :global dnsSentinelFailCount
  :global dnsSentinelLastChange
  :global dnsSentinelStableSince
  :global dnsSentinelRetryDelay
  :global dnsSentinelCloudflarePlainBlockedUntil
  :global dnsSentinelProbeStatus
  :global dnsSentinelProbeReason

  :local nowUptime [/system resource get uptime]
  :if ([:typeof $dnsSentinelFailCount] = "nothing") do={ :set dnsSentinelFailCount 0 }
  :if ([:typeof $dnsSentinelLastChange] = "nothing") do={ :set dnsSentinelLastChange $nowUptime }
  :if ([:typeof $dnsSentinelStableSince] = "nothing") do={ :set dnsSentinelStableSince $nowUptime }
  :if ([:typeof $dnsSentinelRetryDelay] = "nothing") do={ :set dnsSentinelRetryDelay 0s }
  :if ([:typeof $dnsSentinelCloudflarePlainBlockedUntil] = "nothing") do={ :set dnsSentinelCloudflarePlainBlockedUntil 0s }

  :local activeDoh [/ip dns get use-doh-server]
  :local activeServers [:tostr [/ip dns get servers]]
  :local stage ""
  :if ($activeDoh = "https://dns.google/dns-query") do={ :set stage "GOOGLE_DOH" }
  :if ($activeDoh = "https://cloudflare-dns.com/dns-query") do={ :set stage "CLOUDFLARE_DOH" }
  :if (($activeDoh = "") and ($activeServers = "1.1.1.1")) do={ :set stage "PLAIN_CLOUDFLARE" }
  :if (($activeDoh = "") and ($activeServers = "9.9.9.9")) do={ :set stage "PLAIN_QUAD9" }
  :if (($activeDoh = "") and ($activeServers = "77.88.8.8;77.88.8.1")) do={ :set stage "PLAIN_YANDEX" }
  :if ($stage = "") do={ :error "actual DNS configuration is not a supported stage; inspect before retry" }

  [$dnsSentinelProbe]
  :log info ("dns-sentinel: " . $stage . " / " . $dnsSentinelProbeStatus . " / " . $dnsSentinelProbeReason)
  :if ($dnsSentinelProbeStatus = "UPLINK") do={ :return }
  :if (($nowUptime - $dnsSentinelLastChange) < 5m) do={ :return }

  :if ($dnsSentinelProbeStatus = "OK") do={
    :set dnsSentinelFailCount 0
    :local recoveryDelay $dnsSentinelRetryDelay
    :if ($recoveryDelay = 0s) do={ :set recoveryDelay 60m }
    :if (($stage != "GOOGLE_DOH") and (($nowUptime - $dnsSentinelStableSince) >= $recoveryDelay)) do={
      :set dnsSentinelRetryDelay $recoveryDelay
      [$dnsSentinelApplyStage "GOOGLE_DOH"]
    } else={
      :if ($stage = "GOOGLE_DOH") do={ :set dnsSentinelRetryDelay 0s }
    }
    :return ""  }

  :set dnsSentinelFailCount ($dnsSentinelFailCount + 1)
  :if (($dnsSentinelProbeStatus = "SUBSTITUTED") and ($stage = "PLAIN_CLOUDFLARE")) do={
    :set dnsSentinelCloudflarePlainBlockedUntil ($nowUptime + 6h)
  }
  :if ($dnsSentinelFailCount < 3) do={ :return }
  :if ($stage = "PLAIN_YANDEX") do={
    :set dnsSentinelFailCount 3
    :log error "dns-sentinel: all DNS stages are unhealthy; staying on Yandex for the next check"
    :return ""  }

  :local nextStage ""
  :if ($stage = "GOOGLE_DOH") do={ :set nextStage "CLOUDFLARE_DOH" }
  :if ($stage = "CLOUDFLARE_DOH") do={ :set nextStage "PLAIN_CLOUDFLARE" }
  :if ($stage = "PLAIN_CLOUDFLARE") do={ :set nextStage "PLAIN_QUAD9" }
  :if ($stage = "PLAIN_QUAD9") do={ :set nextStage "PLAIN_YANDEX" }
  :if (($nextStage = "PLAIN_CLOUDFLARE") and ($nowUptime < $dnsSentinelCloudflarePlainBlockedUntil)) do={
    :set nextStage "PLAIN_QUAD9"
  }
  :if (($stage = "GOOGLE_DOH") and ($dnsSentinelRetryDelay > 0s)) do={
    :if ($dnsSentinelRetryDelay < 3h) do={
      :set dnsSentinelRetryDelay 3h
    } else={
      :set dnsSentinelRetryDelay 6h
    }
  }
  [$dnsSentinelApplyStage $nextStage]
}

:do {
  [$dnsSentinelMain]
} on-error={
  :log error "dns-sentinel: probe or apply failed; inspect state before the next run"
}
