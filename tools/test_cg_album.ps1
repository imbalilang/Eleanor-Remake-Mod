#requires -Version 7.0
# Real mod code with an in-memory album. No local game profile, game install or save is modified.
param([string]$Managed=(Join-Path $PSScriptRoot '../../Probably Stolen_Data/Managed'))
. (Join-Path $PSScriptRoot 'test_runtime_flows.ps1') -Managed (Resolve-Path $Managed).Path -SmokeOnly
$script:TestPhase='CG album'
$root=Split-Path -Parent $PSScriptRoot
$albumType=[EleanorRomance.ModEntry].Assembly.GetType('EleanorRomance.CgAlbum')
$instanceFlags=[Reflection.BindingFlags]'NonPublic,Instance'
$staticFlags=[Reflection.BindingFlags]'NonPublic,Static'
$routes=$albumType.GetField('Routes',$staticFlags).GetValue($null)
$sync=$albumType.GetMethod('Sync',$instanceFlags)
$count=$albumType.GetProperty('CountAll',$instanceFlags)
$seen=$albumType.GetMethod('Seen',$instanceFlags)
$ctor=$albumType.GetConstructors($instanceFlags)[0]
$store=@{text=$null; writes=0; failRead=$false; failWrite=$false}
$read=[Func[string]]{ if ($store.failRead) { throw 'simulated read error' }; return $store.text }
$write=[Action[string]]{ param($data)
    if ($store.failWrite) { throw 'simulated write error' }
    $store.text=$data; $store.writes++
}
function New-TestAlbum { $ctor.Invoke([object[]]@($read,$write)) }
function Get-AlbumField($obj,$field) { $obj.GetType().GetField($field,$instanceFlags).GetValue($obj) }
function Sync-TestAlbum($obj,[string]$key='') { $sync.Invoke($obj,[object[]]@($key)) }

$album=New-TestAlbum
$keys=@()
$titles=@()
$entries=@()
$expectedRouteCounts=@(9,10,9,9)
Assert ($routes.Count -eq 4) 'Expected 4 routes'
for ($ri=0; $ri -lt $routes.Count; $ri++) {
    $route=$routes[$ri]
    $photos=Get-AlbumField $route 'Photos'
    Assert ($photos.Count -eq $expectedRouteCounts[$ri]) "Route $ri expected $($expectedRouteCounts[$ri]) entries, got $($photos.Count)"
    $titles+=Get-AlbumField $route 'Title'
    foreach ($photo in $photos) {
        $keys+=Get-AlbumField $photo 'Key'
        $titles+=Get-AlbumField $photo 'Title'
        $entries+=$photo
        Assert (!$seen.Invoke($album,@($photo))) 'Unexpected early unlock'
    }
}
$totalSlots = $entries.Count
$plan=Get-Content (Join-Path $root 'docs/CG_CURRENT_PLAN.md') -Raw -Encoding utf8
$expected=@([regex]::Matches($plan,'(?m)^\| \d+ \|.*?`(er_(?:event|ending)_\w+)\.png` \|') | ForEach-Object { $_.Groups[1].Value })
Assert (($keys|Sort-Object -Unique).Count -eq $totalSlots -and ($expected -join '|') -ceq ($keys -join '|')) 'Gallery order differs from CG_CURRENT_PLAN'
Assert ($keys[5] -ceq 'er_event_love_heart_kiss_cg' -and $keys[6] -ceq 'er_event_love_wakeup_cg') 'Love album order does not follow story progression.'
Assert ($keys[10] -ceq 'er_event_maid_steps_cg' -and $keys[11] -ceq 'er_event_maid_shopkeeper_cg' -and $keys[12] -ceq 'er_event_maid_soundcheck_cg' -and $keys[13] -ceq 'er_event_maid_steps_cg_2') 'Maid album order does not follow story progression.'
Assert ($keys[29] -ceq 'er_event_revolution_wrist_cg' -and $keys[30] -ceq 'er_event_revolution_ride_cg') 'Revolution album order does not follow story progression.'
foreach ($key in $keys) {
    Assert (Test-Path -LiteralPath (Join-Path $root "Textures/Items/$key.png")) "Missing CG $key"
}
$source=(Get-Content (Join-Path $root 'src/CgAlbum*.cs') -Raw -Encoding utf8) -join ' '
$labels=@([regex]::Matches($source,'"(er_album_\w+)"')|ForEach-Object { $_.Groups[1].Value }|Sort-Object -Unique)
foreach ($lang in 'zh','en','ja','ko') {
    $map=@{}
    Import-Csv (Join-Path $root "Localization/$lang.csv") -Header 'key','text' -Encoding utf8 | ForEach-Object { $map[$_.key]=$_.text }
    foreach ($k in ($titles+$labels)) { Assert (![string]::IsNullOrWhiteSpace($map[$k])) "$lang missing $k" }
}
"PASS 4 routes (9/10/9/9 = $totalSlots CG slots) in the planned order, runtime files and four languages."

Assert (Sync-TestAlbum $album) 'Fresh album did not open'
Assert (Sync-TestAlbum $album 'er_fake_cg') 'Unrecognized key raised an error'
Assert ($store.writes -eq 0 -and $count.GetValue($album) -eq 0) 'Browsing or missing art granted progress'
foreach ($slot in 16,16,6,28,36,6) { Assert (Sync-TestAlbum $album $keys[$slot]) 'Record failed' }
Assert ($store.writes -eq 4 -and $count.GetValue($album) -eq 4) 'Repeated views were not idempotent'
$reopened=New-TestAlbum
Assert (Sync-TestAlbum $reopened) 'Album failed to reload'
for ($i=0;$i -lt $totalSlots;$i++) {
    Assert ($seen.Invoke($reopened,@($entries[$i])) -eq ($i -in 6,16,28,36)) "Wrong unlock at slot $i"
}
Assert ($store.writes -eq 4) 'Review modified the album'
'PASS empty album, exact unlocks, deduplication and cross-session reload.'

$store.text+="`r`nfuture_key`r`n"+$keys[6]
$store.failRead=$true
$retry=New-TestAlbum
Assert (!(Sync-TestAlbum $retry $keys[3])) 'Read failure went unnoticed'
Assert ($store.writes -eq 4 -and $count.GetValue($retry) -eq 1) 'Read failure clobbered storage or lost this viewing'
$store.failRead=$false
$store.failWrite=$true
Assert (!(Sync-TestAlbum $retry)) 'Write failure went unnoticed'
Assert ($store.writes -eq 4 -and $count.GetValue($retry) -eq 5) 'Viewings did not merge after recovery'
$store.failWrite=$false
Assert (Sync-TestAlbum $retry) 'Save did not recover on next open'
Assert ($store.writes -eq 5 -and $store.text.Contains('future_key')) 'Lost unknown entries'
foreach ($key in $keys) { Assert (Sync-TestAlbum $retry $key) "Could not unlock $key" }
$complete=New-TestAlbum
Assert ((Sync-TestAlbum $complete) -and $count.GetValue($complete) -eq $totalSlots) "Album cannot reach $totalSlots/$totalSlots"
"PASS storage recovery, preservation of previous keys and $totalSlots/$totalSlots completion."

# A previously unlocked overhead illustration still belongs to this chapter.
# Only the turn-around branch should add the back view, even across sessions.
$opening='er_event_maid_costume_cg_2'
$turn='er_event_maid_costume_cg_3'
$overhead='er_event_maid_costume_cg'
$costume=$entries[$keys.IndexOf($opening)]
$frames=$albumType.GetMethod('UnlockedFrames',$instanceFlags)
$order=@(Get-AlbumField $costume 'Frames')
Assert (($order -join '|') -ceq "$opening|$turn|$overhead") 'Costume chapter order changed'
foreach ($key in $order) {
    Assert (Test-Path -LiteralPath (Join-Path $root "Textures/Items/$key.png")) "Missing costume illustration $key"
}
$store.text=$overhead
$legacy=New-TestAlbum
Assert (Sync-TestAlbum $legacy) 'Cannot load old costume unlock'
Assert (($frames.Invoke($legacy,@($costume)) -join '|') -ceq $overhead) 'Legacy unlock lost its photo or revealed a new one'
$store.text=''
$skip=New-TestAlbum
foreach ($key in $opening,$overhead) { Assert (Sync-TestAlbum $skip $key) 'Costume branch 2 failed to save' }
$reload=New-TestAlbum
Assert (Sync-TestAlbum $reload) 'Costume album reload failed'
Assert (($frames.Invoke($reload,@($costume)) -join '|') -ceq "$opening|$overhead") 'Branch 2 revealed the turn or lost a shared photo'
Assert (Sync-TestAlbum $reload $turn) 'Turn image failed to save'
$full=New-TestAlbum
Assert (Sync-TestAlbum $full) 'Full costume album reload failed'
Assert (($frames.Invoke($full,@($costume)) -join '|') -ceq "$opening|$turn|$overhead") 'Order must follow script, not unlock time'
Assert ($count.GetValue($full) -eq 1) 'Three costume frames should occupy one chapter slot'
'PASS costume album legacy key, branch-specific unlocks, ordered replay and chapter count.'

$first='er_event_maid_encore_cg'
$encore=$entries[$keys.IndexOf($first)]
$store.text=$first
$legacy=New-TestAlbum
Assert (Sync-TestAlbum $legacy) 'Cannot load old encore unlock'
Assert (($frames.Invoke($legacy,@($encore)) -join '|') -ceq $first) 'Legacy encore revealed unseen frames'
foreach ($key in $first,"${first}_2","${first}_3") {
    Assert (Test-Path -LiteralPath (Join-Path $root "Textures/Items/$key.png")) "Missing encore illustration $key"
    Assert (Sync-TestAlbum $legacy $key) "Cannot save encore frame $key"
}
$reload=New-TestAlbum
Assert (Sync-TestAlbum $reload) 'Encore album reload failed'
Assert (($frames.Invoke($reload,@($encore)) -join '|') -ceq "$first|${first}_2|${first}_3") 'Incorrect encore replay order'
Assert ($count.GetValue($reload) -eq 1) 'Encore should occupy one chapter slot'
'PASS encore album legacy key, ordered replay and chapter count.'

$apronKey='er_event_maid_steps_cg'
$apronEntry=$entries[$keys.IndexOf($apronKey)]
$stepsKeys=@('er_event_maid_steps_cg_2','er_event_maid_steps_cg_3','er_event_maid_steps_cg_4')
$stepsEntry=$entries[$keys.IndexOf($stepsKeys[0])]
$store.text=$apronKey
$legacyApron=New-TestAlbum
Assert (Sync-TestAlbum $legacyApron) 'Cannot load old steps/apron unlock'
Assert (($frames.Invoke($legacyApron,@($apronEntry)) -join '|') -ceq $apronKey) 'Legacy steps key did not migrate to apron daily slot'
Assert (($frames.Invoke($legacyApron,@($stepsEntry)) -join '|') -ceq '') 'Legacy steps key unexpectedly unlocked new 3-frame steps CGs'
foreach ($key in $stepsKeys) {
    Assert (Test-Path -LiteralPath (Join-Path $root "Textures/Items/$key.png")) "Missing new steps illustration $key"
    Assert (Sync-TestAlbum $legacyApron $key) "Cannot save steps frame $key"
}
$stepsReload=New-TestAlbum
Assert (Sync-TestAlbum $stepsReload) 'Steps album reload failed'
Assert (($frames.Invoke($stepsReload,@($stepsEntry)) -join '|') -ceq ($stepsKeys -join '|')) 'Incorrect steps 3-frame replay order'
Assert ($count.GetValue($stepsReload) -eq 2) 'Apron daily + 3-frame steps should occupy two distinct album slots'
'PASS maid_night_steps 3-frame sequence and legacy key preservation on v2_apron_prep.'

# Verify Love route multi-frame entries (supper 3-frame, wakeup 3-frame, bathhouse branch-specific 3-frame)
foreach ($spec in @(
    @{ name='love_night_supper'; keys=@('er_event_love_supper_cg','er_event_love_supper_cg_2','er_event_love_supper_cg_3') },
    @{ name='love_night_stay'; keys=@('er_event_love_wakeup_cg','er_event_love_wakeup_cg_2','er_event_love_wakeup_cg_3') }
)) {
    $firstKey = $spec.keys[0]
    $entry = $entries[$keys.IndexOf($firstKey)]
    $store.text = $firstKey
    $leg = New-TestAlbum
    Assert (Sync-TestAlbum $leg) "Cannot load legacy $($spec.name)"
    Assert (($frames.Invoke($leg,@($entry)) -join '|') -ceq $firstKey) "Legacy $($spec.name) leaked unseen frames"
    foreach ($k in $spec.keys) {
        Assert (Test-Path -LiteralPath (Join-Path $root "Textures/Items/$k.png")) "Missing $($spec.name) art $k"
        Assert (Sync-TestAlbum $leg $k) "Cannot save $($spec.name) frame $k"
    }
    $rel = New-TestAlbum
    Assert (Sync-TestAlbum $rel) "Reload failed for $($spec.name)"
    Assert (($frames.Invoke($rel,@($entry)) -join '|') -ceq ($spec.keys -join '|')) "Wrong order for $($spec.name)"
}
$bathKeys = @('er_event_love_bathhouse_cg','er_event_love_bathhouse_cg_2','er_event_love_bathhouse_cg_3')
$bathEntry = $entries[$keys.IndexOf($bathKeys[0])]
foreach ($k in $bathKeys) { Assert (Test-Path -LiteralPath (Join-Path $root "Textures/Items/$k.png")) "Missing bathhouse art $k" }
$store.text = ''
$b1 = New-TestAlbum
foreach ($k in $bathKeys[0],$bathKeys[1]) { Assert (Sync-TestAlbum $b1 $k) "Bathhouse branch 1 failed to save $k" }
$b1Rel = New-TestAlbum; Assert (Sync-TestAlbum $b1Rel)
Assert (($frames.Invoke($b1Rel,@($bathEntry)) -join '|') -ceq "$($bathKeys[0])|$($bathKeys[1])") 'Bathhouse branch 1 leaked CG03'
Assert (Sync-TestAlbum $b1Rel $bathKeys[2]) 'Bathhouse branch 2 failed to save CG03'
$bFull = New-TestAlbum; Assert (Sync-TestAlbum $bFull)
Assert (($frames.Invoke($bFull,@($bathEntry)) -join '|') -ceq ($bathKeys -join '|')) 'Bathhouse full replay order mismatch'
'PASS love route multi-frame entries (supper 3-frame, wakeup 3-frame, bathhouse branch-specific unlocks).'

# Verify Dual route multi-frame entries (bath 3-frame, fireworks 3-frame w/ legacy key, hotel 3-frame)
foreach ($spec in @(
    @{ name='dual_night_bath'; keys=@('er_event_harem_bath_cg','er_event_harem_bath_cg_2','er_event_harem_bath_cg_3'); legacy='er_event_harem_bath_cg' },
    @{ name='dual_night_fireworks'; keys=@('er_event_harem_fireworks_cg_2','er_event_harem_fireworks_cg','er_event_harem_fireworks_cg_3'); legacy='er_event_harem_fireworks_cg' },
    @{ name='dual_night_hotel'; keys=@('er_event_harem_hotel_cg','er_event_harem_hotel_cg_2','er_event_harem_hotel_cg_3'); legacy='er_event_harem_hotel_cg' }
)) {
    $entry = $entries[$keys.IndexOf($spec.keys[0])]
    $store.text = $spec.legacy
    $leg = New-TestAlbum
    Assert (Sync-TestAlbum $leg) "Cannot load legacy $($spec.name)"
    Assert (($frames.Invoke($leg,@($entry)) -join '|') -ceq $spec.legacy) "Legacy $($spec.name) leaked unseen frames"
    foreach ($k in $spec.keys) {
        Assert (Test-Path -LiteralPath (Join-Path $root "Textures/Items/$k.png")) "Missing $($spec.name) art $k"
        Assert (Sync-TestAlbum $leg $k) "Cannot save $($spec.name) frame $k"
    }
    $rel = New-TestAlbum
    Assert (Sync-TestAlbum $rel) "Reload failed for $($spec.name)"
    Assert (($frames.Invoke($rel,@($entry)) -join '|') -ceq ($spec.keys -join '|')) "Wrong order for $($spec.name)"
}
'PASS dual route multi-frame entries (bath 3-frame, fireworks 3-frame legacy-preserving, hotel 3-frame).'

# Verify Revolution route multi-frame entries (departure 3-frame, jacket 3-frame, barracks 3-frame)
foreach ($spec in @(
    @{ name='rev_night_departure'; keys=@('er_event_revolution_departure_cg','er_event_revolution_departure_cg_2','er_event_revolution_departure_cg_3'); legacy='er_event_revolution_departure_cg' },
    @{ name='rev_night_jacket'; keys=@('er_event_revolution_jacket_cg','er_event_revolution_jacket_cg_2','er_event_revolution_jacket_cg_3'); legacy='er_event_revolution_jacket_cg' },
    @{ name='rev_night_barracks'; keys=@('er_event_revolution_barracks_cg','er_event_revolution_barracks_cg_2','er_event_revolution_barracks_cg_3'); legacy='er_event_revolution_barracks_cg' }
)) {
    $entry = $entries[$keys.IndexOf($spec.keys[0])]
    $store.text = $spec.legacy
    $leg = New-TestAlbum
    Assert (Sync-TestAlbum $leg) "Cannot load legacy $($spec.name)"
    Assert (($frames.Invoke($leg,@($entry)) -join '|') -ceq $spec.legacy) "Legacy $($spec.name) leaked unseen frames"
    foreach ($k in $spec.keys) {
        Assert (Test-Path -LiteralPath (Join-Path $root "Textures/Items/$k.png")) "Missing $($spec.name) art $k"
        Assert (Sync-TestAlbum $leg $k) "Cannot save $($spec.name) frame $k"
    }
    $rel = New-TestAlbum
    Assert (Sync-TestAlbum $rel) "Reload failed for $($spec.name)"
    Assert (($frames.Invoke($rel,@($entry)) -join '|') -ceq ($spec.keys -join '|')) "Wrong order for $($spec.name)"
}
'PASS revolution route multi-frame entries (departure 3-frame, jacket 3-frame, barracks 3-frame).'

# Guard the story/view boundary in the compiled assembly. The fixture does not run a Unity renderer.
$uiType=GetCType $mod 'EleanorRomance.EndingPageUI'
foreach ($pair in @(@('ShowRoutePage',2),@('SetPage',1),@('GetCgSprite',0))) {
    $calls=($uiType.Methods|Where-Object Name -eq $pair[0]).Body.Instructions |
        Where-Object { $_.Operand -is [Mono.Cecil.MethodReference] -and $_.Operand.Name -eq 'TrackCg' }
    Assert (@($calls).Count -eq $pair[1]) "Unexpected capture paths in $($pair[0])"
}
$view=$mod.MainModule.GetTypes()|Where-Object FullName -like 'EleanorRomance.EndingPageUI/AlbumView*'
$forbidden=@($view.Methods.Body.Instructions | Where-Object {
    $_.Operand -is [Mono.Cecil.MethodReference] -and $_.Operand.Name -in 'TrackCg','ShowRoutePage','ShowStoryScene','ShowChapterPage','BindContinue','SetPage'
})
Assert ($view -and $forbidden.Count -eq 0) 'Album can start a story or grant an unlock'
'PASS capture sites and read-only viewer boundary.'
