Attribute VB_Name = "PrepareQueue"
Option Explicit
' Import both CSV files as TEXT columns into Current and History.
' Run this macro in a new local workbook; it creates/clears Queue and Review.
Private Function ValidID(ByVal s As String) As Boolean
    Dim i As Long, c As String
    If Len(s) < 1 Or Len(s) > 40 Then Exit Function
    For i = 1 To Len(s)
        c = Mid$(s, i, 1)
        If InStr(1, "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-", c, vbBinaryCompare) = 0 Then Exit Function
    Next i
    ValidID = True
End Function
Private Function ValidRow(ByVal a As Variant) As Boolean
    Dim d As Date, n As Long, i As Long
    On Error GoTo Invalid
    If Not (ValidID(a(1)) And ValidID(a(3)) And ValidID(a(4))) Then Exit Function
    If Not a(2) Like "####-##-##" Then Exit Function
    If CLng(Left$(a(2), 4)) < 1900 Then Exit Function
    d = DateSerial(CInt(Left$(a(2), 4)), CInt(Mid$(a(2), 6, 2)), CInt(Right$(a(2), 2)))
    If Format$(d, "yyyy-mm-dd") <> a(2) Then Exit Function
    If a(5) <> "IN" And a(5) <> "OUT" Then Exit Function
    If Len(a(6)) < 1 Or Len(a(6)) > 6 Or Left$(a(6), 1) = "0" Then Exit Function
    For i = 1 To Len(a(6))
        If Not Mid$(a(6), i, 1) Like "#" Then Exit Function
    Next i
    n = CLng(a(6))
    ValidRow = n >= 1 And n <= 999999
Invalid:
End Function
Private Function SheetFor(ByVal nm As String) As Worksheet
    On Error Resume Next
    Set SheetFor = ThisWorkbook.Worksheets(nm)
    On Error GoTo 0
    If SheetFor Is Nothing Then
        Set SheetFor = ThisWorkbook.Worksheets.Add
        SheetFor.Name = nm
    End If
End Function
Private Function ReadRow(ByVal ws As Worksheet, ByVal row As Long) As Variant
    Dim a(1 To 6) As String, i As Long
    For i = 1 To 6
        If ws.Cells(row, i).HasFormula Then Err.Raise 5, , "Formula in input"
        a(i) = Trim$(CStr(ws.Cells(row, i).Value2))
    Next i
    ReadRow = a
End Function
Private Function RowKey(ByVal a As Variant) As String
    RowKey = a(1) & "|" & a(2) & "|" & a(3) & "|" & a(4) & "|" & a(5) & "|" & a(6)
End Function
Private Sub CheckHeader(ByVal ws As Worksheet)
    Dim h As Variant, i As Long
    h = Split("transaction_id,date,site,sku,direction,quantity", ",")
    For i = 0 To 5
        If CStr(ws.Cells(1, i + 1).Value2) <> h(i) Then Err.Raise 5, , "Invalid header"
    Next i
    If ws.UsedRange.Column + ws.UsedRange.Columns.Count - 1 > 6 Then Err.Raise 5, , "Extra columns"
End Sub
Private Function LastRow(ByVal ws As Worksheet) As Long
    Dim cell As Range
    Set cell = ws.Cells.Find(What:="*", After:=ws.Cells(1, 1), LookIn:=xlFormulas, SearchOrder:=xlByRows, SearchDirection:=xlPrevious)
    If cell Is Nothing Then LastRow = 1 Else LastRow = cell.Row
End Function
Public Sub BuildQueue()
    BuildQueueCore True
End Sub
Public Sub BuildQueueSilent()
    BuildQueueCore False
End Sub
Private Sub BuildQueueCore(ByVal showResult As Boolean)
    Dim cur As Worksheet, hist As Worksheet, out As Worksheet, review As Worksheet
    Dim known As Object, seen As Object, a As Variant, h As Variant, i As Long, j As Long, nextRow As Long, status As String, blocked As Boolean
    On Error GoTo Abort
    Set out = SheetFor("Queue"): Set review = SheetFor("Review")
    out.Cells.Clear: review.Cells.Clear
    review.Range("H1").Value = "HOLD"
    Set cur = ThisWorkbook.Worksheets("Current"): Set hist = ThisWorkbook.Worksheets("History")
    CheckHeader cur: CheckHeader hist
    Set known = CreateObject("Scripting.Dictionary"): Set seen = CreateObject("Scripting.Dictionary")
    out.Range("A:F").NumberFormat = "@": review.Range("A:G").NumberFormat = "@"
    h = Split("transaction_id,date,site,sku,direction,quantity", ",")
    For j = 1 To 6
        out.Cells(1, j).Value = h(j - 1): review.Cells(1, j).Value = h(j - 1)
    Next j
    review.Cells(1, 7).Value = "status"
    For i = 2 To LastRow(hist)
        a = ReadRow(hist, i)
        If Not ValidRow(a) Then Err.Raise 5, , "Invalid history"
        If known.Exists(a(1)) Then Err.Raise 5, , "Duplicate history"
        known.Add a(1), RowKey(a): seen.Add a(1), RowKey(a)
    Next i
    nextRow = 2
    For i = 2 To LastRow(cur)
        a = ReadRow(cur, i)
        If Not ValidRow(a) Then
            status = "INVALID": blocked = True
        ElseIf seen.Exists(a(1)) Then
            If seen(a(1)) <> RowKey(a) Then
                status = "CONFLICT": blocked = True
            ElseIf known.Exists(a(1)) Then
                status = "HISTORY_DUPLICATE"
            Else
                status = "BATCH_DUPLICATE"
            End If
        Else
            status = "READY": seen.Add a(1), RowKey(a)
            For j = 1 To 6: out.Cells(nextRow, j).Value = a(j): Next j
            nextRow = nextRow + 1
        End If
        ' Prefix potentially executable spreadsheet text with apostrophe.
        For j = 1 To 6: review.Cells(i, j).Value = "'" & a(j): Next j
        review.Cells(i, 7).Value = status
    Next i
    If blocked Then
        If nextRow > 2 Then out.Range("A2:F" & (nextRow - 1)).ClearContents
        review.Range("H1").Value = "HOLD"
    ElseIf nextRow = 2 Then
        review.Range("H1").Value = "EMPTY"
    Else
        out.Range("A1:F" & (nextRow - 1)).Sort Key1:=out.Range("B2"), Order1:=xlAscending, Key2:=out.Range("A2"), Order2:=xlAscending, Header:=xlYes
        review.Range("H1").Value = "READY"
    End If
    If showResult Then MsgBox CStr(review.Range("H1").Value)
    Exit Sub
Abort:
    If Not out Is Nothing Then out.Cells.Clear
    If Not review Is Nothing Then review.Range("H1").Value = "HOLD"
    If showResult Then MsgBox "HOLD: " & Err.Description
End Sub
