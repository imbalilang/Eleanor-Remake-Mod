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
$routeCount=$albumType.GetMethod('Count',$instanceFlags)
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
$expectedRouteCounts=@(16,16,16,16)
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
# Expand the planned first images independently using the actual compiled stage commands.
$chapters=[EleanorRomance.ModEntry].Assembly.GetType('EleanorRomance.ChapterScripts').GetField('All',$staticFlags).GetValue($null)
$expected=@()
$sequences=@{}
foreach ($row in [regex]::Matches($plan,'(?m)^\| \d+ \|[^|]+\| `(\w+)` \|.*?`(er_(?:event|ending)_\w+)\.png` \|')) {
    $id=$row.Groups[1].Value
    $first=$row.Groups[2].Value
    $expected+=$first
    $chapter=$chapters | Where-Object { (Get-AlbumField $_ 'Id') -ceq $id }
    if (!$chapter) { continue }
    $lines=@(Get-AlbumField $chapter 'PostCg')
    foreach ($choice in (Get-AlbumField $chapter 'PostChoices')) {
        $lines+=@(Get-AlbumField $choice 'Reply')
    }
    $lines+=@(Get-AlbumField $chapter 'PostMerge')
    $more=@($lines | Where-Object { $_ -clike '切图　*' } | ForEach-Object { $_.Substring(3).Trim() } | Select-Object -Unique)
    if ($more.Count) {
        $sequences[$id]=@($first)+$more
        $expected+=$more
    }
}
Assert ($sequences.Count -eq 14 -and $totalSlots -eq 64) 'Expected 14 multi-image scenes and 64 photos'
Assert (($sequences['love_night_book'] -join '|') -ceq 'er_event_love_book_cg|er_event_love_book_cg_2') 'Incorrect book sequence'
Assert (($sequences['rev_ride'] -join '|') -ceq 'er_event_revolution_ride_cg|er_event_revolution_ride_cg_2') 'Incorrect rev_ride sequence'
Assert ($albumType.GetField('Total',$staticFlags).GetValue($null) -eq $totalSlots) 'Incorrect total'
Assert (($keys|Sort-Object -Unique).Count -eq $totalSlots -and ($expected -join '|') -ceq ($keys -join '|')) 'Gallery order differs from CG_CURRENT_PLAN or stage scripts'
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
"PASS 4 routes ($($expectedRouteCounts -join '/') = $totalSlots CG slots) in the planned order, runtime files and four languages."

Assert (Sync-TestAlbum $album) 'Fresh album did not open'
Assert (Sync-TestAlbum $album 'er_fake_cg') 'Unrecognized key raised an error'
Assert ($store.writes -eq 0 -and $count.GetValue($album) -eq 0) 'Browsing or missing art granted progress'
foreach ($slot in 16,16,6,42,60,6) { Assert (Sync-TestAlbum $album $keys[$slot]) 'Record failed' }
Assert ($store.writes -eq 4 -and $count.GetValue($album) -eq 4) 'Repeated views were not idempotent'
$reopened=New-TestAlbum
Assert (Sync-TestAlbum $reopened) 'Album failed to reload'
for ($i=0;$i -lt $totalSlots;$i++) {
    Assert ($seen.Invoke($reopened,@($entries[$i])) -eq ($i -in 6,16,42,60)) "Wrong unlock at slot $i"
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
for ($i=0; $i -lt $routes.Count; $i++) {
    Assert ($routeCount.Invoke($complete,@($routes[$i])) -eq $expectedRouteCounts[$i]) "Incorrect completed route counter $i"
}
"PASS storage recovery, preservation of previous keys and $totalSlots/$totalSlots completion."

# Each slot has its own key. A legacy file containing only one key reveals only that image,
# including the former opening images that are now frame 2 or 3.
$frameKeys=@()
foreach ($id in $sequences.Keys) {
    $order=$sequences[$id]
    $expectedFrames = if ($id -in @('love_night_book', 'rev_ride')) { 2 } else { 3 }
    Assert ($order.Count -eq $expectedFrames) "Expected $expectedFrames frames for $id"
    $frameKeys+=$order
    $start=$keys.IndexOf($order[0])
    for ($i=0; $i -lt $order.Count; $i++) {
        $entry=$entries[$start+$i]
        Assert ((Get-AlbumField $entry 'FrameNumber') -eq ($i+1)) "Incorrect frame number in $id"
        Assert ((Get-AlbumField $entry 'Title') -ceq (Get-AlbumField $entries[$start] 'Title')) "Wrong title in $id"
    }
    $cases = if ($order.Count -eq 2) {
        @(@{ indexes=@(0) },@{ indexes=@(1) },@{ indexes=@(0,1) })
    } else {
        @(@{ indexes=@(0,1) },@{ indexes=@(0,2) },@{ indexes=@(2,0,1) })
    }
    foreach ($chosen in $cases) {
        $store.text=''
        $branch=New-TestAlbum
        foreach ($i in $chosen.indexes) {
            Assert (Sync-TestAlbum $branch $order[$i]) "Save failed for $id"
        }
        $reload=New-TestAlbum
        Assert (Sync-TestAlbum $reload) "Reload failed for $id"
        Assert ($count.GetValue($reload) -eq $chosen.indexes.Count) "Wrong photo count for $id"
        for ($i=0; $i -lt $order.Count; $i++) {
            Assert ($seen.Invoke($reload,@($entries[$start+$i])) -eq ($i -in $chosen.indexes)) "Incorrect branch unlock for $id frame $i"
        }
    }
}
foreach ($entry in $entries) {
    $store.text=Get-AlbumField $entry 'Key'
    $legacy=New-TestAlbum
    Assert (Sync-TestAlbum $legacy) 'Could not load a single legacy key'
    Assert ($count.GetValue($legacy) -eq 1 -and $seen.Invoke($legacy,@($entry))) "Wrong legacy unlock for $($store.text)"
    if ($store.text -notin $frameKeys) {
        Assert ((Get-AlbumField $entry 'FrameNumber') -eq 0) "Single photo received a frame number"
    }
}
"PASS independent legacy unlocks, skipped branches, frame numbering and script order across all $($sequences.Count) sequences."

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

# Unity starts a color tween when Button.colors is assigned on an active button.
$click = Method $mod 'EleanorRomance.EndingPageUI/AlbumView' 'Click' 3
$tintCalls = @($click.Body.Instructions | Where-Object {
    $_.Operand -is [Mono.Cecil.MethodReference] -and $_.Operand.Name -in 'get_normalColor','SetColor','set_colors'
} | ForEach-Object { $_.Operand.Name })
Assert (($tintCalls -join ',') -like '*get_normalColor,SetColor,set_colors') 'Album buttons must start at their normal tint before Unity starts the transition'
'PASS album button initial tint precedes color transitions (assembly inspection).'

# Inspect the compiled menu hook. Unity serializes OnOption as a persistent listener.
$insert = ($uiType.Methods | Where-Object Name -eq 'AddAlbumButton').Body.Instructions
$calls = @($insert | Where-Object { $_.Operand -is [Mono.Cecil.MethodReference] } | ForEach-Object { $_.Operand.Name })
foreach ($call in 'Instantiate','SetSiblingIndex','set_onClick','AddListener','set_sizeDelta') {
    Assert ($calls -contains $call) "Missing native menu integration: $call"
}
Assert ($calls -notcontains 'NewImage' -and $calls -notcontains 'OnOption') 'The album must reuse the native button without opening settings'
$cleanup = ($uiType.Methods | Where-Object Name -eq 'RemoveAlbumMenu').Body.Instructions
foreach ($call in 'Destroy','set_sizeDelta') {
    Assert ($cleanup.Operand.Name -contains $call) "Missing menu cleanup: $call"
}
'PASS native menu clone, listener replacement and layout cleanup (assembly inspection).'
