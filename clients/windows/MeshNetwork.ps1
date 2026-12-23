$ErrorActionPreference='Stop'
[Console]::InputEncoding=[Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$p=[Console]::In.ReadToEnd() | ConvertFrom-Json
# The MESH worker creates this adapter itself; nothing here is chosen by a caller.
$name='fcmesh0'
$test=$p.test -eq $true
$dns=if($test){@('198.18.0.1')}else{@('1.1.1.1','9.9.9.9')}
$namespace=if($test){'.fcmesh-ci.invalid'}else{'.'}
# The worker carries IPv4 only. IPv6 is routed into the adapter as well, so it is dropped there
# and never leaves through the physical network next to the tunnel.
$routes=if($test){@('198.18.0.1/32','fd79:fc:1::1/128')}else{@('0.0.0.0/1','128.0.0.0/1','::/1','8000::/1')}
$local4='10.79.1.2'
$local6='fd79:fc:1::2'
$label='FamilyConnect MESH '+$name
function Adapter {Get-NetAdapter -Name $name -IncludeHidden -ErrorAction SilentlyContinue}
switch($p.operation){
 'preflight' {
  if(Adapter){throw 'adapter exists'}
  foreach($prefix in $routes){if(Get-NetRoute -DestinationPrefix $prefix -ErrorAction SilentlyContinue){throw 'route conflict'}}
  $policies=@(Get-DnsClientNrptPolicy -Effective)
  $rules=@(Get-DnsClientNrptRule)
  if(!$test -and ($policies.Count -gt 0 -or $rules.Count -gt 0)){throw 'existing DNS policy'}
  if($test -and ($rules | Where-Object {$_.Namespace -contains $namespace})){throw 'test DNS policy conflict'}
  # The worker binds its own sockets to this interface, so they never enter the tunnel.
  if($test){$index=(Get-NetIPAddress -IPAddress '127.0.0.1' -AddressFamily IPv4).InterfaceIndex}
  else {
   $route=Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue | Where-Object {$_.InterfaceAlias -notmatch '^fc(tcp|awg|mesh)' } | Sort-Object @{Expression={$_.RouteMetric+$_.InterfaceMetric}} | Select-Object -First 1
   $index=if($route){$route.InterfaceIndex}else{0}
  }
  @{index=[int]$index} | ConvertTo-Json -Compress
 }
 'apply' {
  # The worker reports its packet path once the adapter exists; Windows may list it a moment later.
  $deadline=[DateTime]::UtcNow.AddSeconds(5)
  do{$adapter=Adapter;if($adapter){break};Start-Sleep -Milliseconds 200}while([DateTime]::UtcNow -lt $deadline)
  if(!$adapter){throw 'adapter not ready'}
  $index=$adapter.ifIndex
  $metric=if($test){5000}else{5}
  Set-NetIPInterface -InterfaceIndex $index -AddressFamily IPv4 -Dhcp Disabled -InterfaceMetric $metric -NlMtuBytes 1280
  Set-NetIPInterface -InterfaceIndex $index -AddressFamily IPv6 -InterfaceMetric $metric -NlMtuBytes 1280
  New-NetIPAddress -InterfaceIndex $index -IPAddress $local4 -PrefixLength 32 -PolicyStore ActiveStore | Out-Null
  New-NetIPAddress -InterfaceIndex $index -IPAddress $local6 -PrefixLength 128 -PolicyStore ActiveStore | Out-Null
  foreach($prefix in $routes){
   $hop=if($prefix.Contains(':')){'::'}else{'0.0.0.0'}
   New-NetRoute -InterfaceIndex $index -DestinationPrefix $prefix -NextHop $hop -RouteMetric 5 -PolicyStore ActiveStore | Out-Null
  }
  Set-DnsClient -InterfaceIndex $index -RegisterThisConnectionsAddress $false
  Set-DnsClientServerAddress -InterfaceIndex $index -ServerAddresses $dns
  if(Get-DnsClientNrptRule | Where-Object {$_.DisplayName -eq $label}){throw 'DNS rule exists'}
  Add-DnsClientNrptRule -Namespace $namespace -NameServers $dns -DisplayName $label | Out-Null
  $deadline=[DateTime]::UtcNow.AddSeconds(12)
  do {
   $addresses=@(Get-NetIPAddress -InterfaceIndex $index | Where-Object {$_.IPAddress -in @($local4,$local6)})
   if($addresses.Count -eq 2 -and !($addresses | Where-Object {$_.AddressState -ne 'Preferred'})){break}
   Start-Sleep -Milliseconds 200
  }while([DateTime]::UtcNow -lt $deadline)
  if($addresses.Count -ne 2 -or ($addresses | Where-Object {$_.AddressState -ne 'Preferred'})){throw 'address not usable'}
  @{ready=$true} | ConvertTo-Json -Compress
 }
 'cleanup' {
  $failure=$null
  foreach($rule in @(Get-DnsClientNrptRule | Where-Object {$_.DisplayName -eq $label})){
   if(@($rule.Namespace).Count -ne 1 -or @($rule.Namespace)[0] -ne $namespace -or (@($rule.NameServers) -join ',') -ne ($dns -join ',')){throw 'DNS rule ownership conflict'}
   Remove-DnsClientNrptRule -Name $rule.Name -Force
  }
  $adapter=Adapter
  if($adapter){
   $index=$adapter.ifIndex
   # Windows may still be removing the adapter of a worker that has just ended, and its settings go
   # with it. A failed step is therefore judged below, by whether the adapter is gone.
   try {
   foreach($prefix in $routes){Get-NetRoute -InterfaceIndex $index -DestinationPrefix $prefix -ErrorAction SilentlyContinue | Remove-NetRoute -Confirm:$false}
   Get-NetIPAddress -InterfaceIndex $index -ErrorAction SilentlyContinue | Where-Object {$_.IPAddress -in @($local4,$local6)} | Remove-NetIPAddress -Confirm:$false
   Set-DnsClientServerAddress -InterfaceIndex $index -ResetServerAddresses
   } catch {$failure=$_}
  }
  # The worker owns the adapter and has been stopped before this call.
  $deadline=[DateTime]::UtcNow.AddSeconds(15)
  while((Adapter) -and [DateTime]::UtcNow -lt $deadline){Start-Sleep -Milliseconds 200}
  if(Adapter){if($failure){throw $failure};throw 'adapter remains'}
  @{clean=$true} | ConvertTo-Json -Compress
 }
 default {throw 'invalid operation'}
}
exit 0
