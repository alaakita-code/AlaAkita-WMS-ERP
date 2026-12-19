# Run the imported VBA using normal Excel security policy and independently verify its output.
param([Parameter(Mandatory=$true)][string]$Workbook,[string]$Current="data/current.csv",[string]$History="data/history.csv",[Parameter(Mandatory=$true)][string]$Report,[string]$Python="python")
$ErrorActionPreference="Stop"
$root=Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$bookPath=(Resolve-Path -LiteralPath $Workbook).Path
if([IO.Path]::GetExtension($bookPath) -ne ".xlsm"){throw "Use the generated lab .xlsm only."}
$reportPath=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Report)
if(Test-Path -LiteralPath $reportPath){throw "Use a new report path."}
$excel=$null;$book=$null
try {
 $excel=New-Object -ComObject Excel.Application
 $excel.Visible=$true
 $excel.AutomationSecurity=2 # msoAutomationSecurityByUI; respect user's macro policy.
 $book=$excel.Workbooks.Open($bookPath,0,$true)
 $excel.Run("'"+$book.Name.Replace("'","''")+"'!BuildQueueSilent")
 $rv=$book.Worksheets.Item("Review");$q=$book.Worksheets.Item("Queue")
 $state=[string]$rv.Range("H1").Value2
 $counts=[ordered]@{READY=0;HISTORY_DUPLICATE=0;BATCH_DUPLICATE=0;INVALID=0;CONFLICT=0}
 $last=$rv.Cells.Item($rv.Rows.Count,7).End(-4162).Row
 for($i=2;$i -le $last;$i++){ $s=[string]$rv.Cells.Item($i,7).Value2;if(-not $counts.Contains($s)){throw "Unexpected review status"};$counts[$s]++ }
 $rows=New-Object System.Collections.ArrayList
 $last=$q.Cells.Item($q.Rows.Count,1).End(-4162).Row
 for($i=2;$i -le $last;$i++){
   $r=@();for($j=1;$j -le 6;$j++){$r+= [string]$q.Cells.Item($i,$j).Value2}
   [void]$rows.Add($r)
 }
 $reportObj=[ordered]@{status=$state;queue=@($rows.ToArray());counts=$counts}
 $json=$reportObj | ConvertTo-Json -Depth 8
 [IO.File]::WriteAllText($reportPath,$json,(New-Object Text.UTF8Encoding($false)))
 & $Python "$root\excel_bridge.py" compare $Current $History $reportPath
 if($LASTEXITCODE -ne 0){exit 2}
} finally {
 if($book){try{$book.Close($false)}catch{}}
 if($excel){try{$excel.Quit()}catch{}}
}
