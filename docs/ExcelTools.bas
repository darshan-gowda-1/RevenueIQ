Attribute VB_Name = "RevenueIQTools"
Option Explicit

' Optional tools for Excel desktop. Import into a COPY of RevenueIQ.xlsx saved as .xlsm.
' Run RefreshCampaigns first. Choose output/cohorts.csv when prompted.
Public Sub RefreshCampaigns()
    Dim file As Variant, q As String, wb As Workbook, t As ListObject, c As Worksheet
    Dim pc As PivotCache, pt As PivotTable, co As ChartObject, src As Range
    Set wb = ThisWorkbook
    file = Application.GetOpenFilename("CSV files (*.csv),*.csv")
    If VarType(file) = vbBoolean Then Exit Sub
    If LCase(Dir(file)) <> "cohorts.csv" Then Err.Raise 5, , "Select cohorts.csv from the output directory."
    If HasTab("Campaign pivot") Then Err.Raise 5, , "Use Refresh All on the existing report."
    Set c = wb.Sheets.Add(After:=wb.Sheets(wb.Sheets.Count))
    c.Name = "Campaign pivot"
    q = "let Raw = Csv.Document(File.Contents(""" & Replace(file, """", """""") & """),[Delimiter="","", Encoding=65001])," & _
        " Headers = Table.PromoteHeaders(Raw), Selected = Table.SelectColumns(Headers,{""cohort"",""arm"",""customers"",""visits"",""buyers"",""sales""})," & _
        " Typed = Table.TransformColumnTypes(Selected,{{""customers"", Int64.Type},{""visits"", Int64.Type},{""buyers"", Int64.Type},{""sales"", type number}},""en-US"") in Typed"
    wb.Queries.Add Name:="CampaignData", Formula:=q
    Set t = c.ListObjects.Add(SourceType:=xlSrcExternal, Source:="OLEDB;Provider=Microsoft.Mashup.OleDb.1;Data Source=$Workbook$;Location=CampaignData;Extended Properties="""";", Destination:=c.Range("B25"))
    t.Name = "CampaignInput"
    With t.QueryTable
        .CommandType = xlCmdSql
        .CommandText = "SELECT * FROM [CampaignData]"
        .Refresh BackgroundQuery:=False
    End With
    If t.ListRows.Count <> 12 Then Err.Raise 5, , "Unexpected segment count."
    Set pc = wb.PivotCaches.Create(SourceType:=xlDatabase, SourceData:=t.Name)
    Set pt = pc.CreatePivotTable(TableDestination:=c.Range("B3"), TableName:="CampaignPivot")
    pt.PivotFields("cohort").Orientation = xlRowField
    pt.PivotFields("arm").Orientation = xlColumnField
    pt.AddDataField pt.PivotFields("sales"), "Observed sales", xlSum
    pt.DataFields(1).NumberFormat = "$#,##0.00"
    Set co = c.ChartObjects.Add(c.Range("I3").Left, c.Range("I3").Top, 520, 300)
    co.Chart.SetSourceData pt.TableRange1
    co.Chart.ChartType = xlColumnClustered
    co.Chart.HasTitle = True
    co.Chart.ChartTitle.Text = "Observed sales by segment and campaign"
    c.Range("B11").Value = "Selected campaign"
    c.Range("C11").Value = "Men"
    c.Range("B12").Value = "Matching segments"
    c.Range("C12").Formula = "=COUNTIFS(CampaignInput[arm],C11)"
    c.Range("B13").Value = "Total sales"
    c.Range("C13").Formula = "=SUMIFS(CampaignInput[sales],CampaignInput[arm],C11)"
    c.Range("B14").Value = "Purchase rate"
    c.Range("C14").Formula2 = "=XLOOKUP(C11,Campaigns!B11:B13,Campaigns!G11:G13)"
    c.Range("C14").NumberFormat = "0.00%"
    c.Range("B16").Formula2 = "=SORT(UNIQUE(CampaignInput[cohort]))"
    c.Columns("B:G").AutoFit
    MsgBox "Refresh All updates the query. Refresh the pivot after the query completes. The original comparison remains a snapshot."
End Sub

Private Function HasTab(ByVal tabName As String) As Boolean
    Dim s As Worksheet
    For Each s In ThisWorkbook.Worksheets
        If s.Name = tabName Then HasTab = True
    Next s
End Function

Public Sub FindBreakEven()
    Dim s As Worksheet
    If HasTab("Break even") Then Exit Sub
    Set s = ThisWorkbook.Worksheets.Add
    s.Name = "Break even"
    s.Range("B2").Value = "Break-even send price for the men's email"
    s.Range("B4").Value = "Price per send"
    s.Range("C4").Value = 0.05
    s.Range("B5").Value = "Net per send"
    s.Range("C5").Formula = "=Campaigns!I12*Campaigns!E7-C4"
    s.Range("C5").GoalSeek Goal:=0, ChangingCell:=s.Range("C4")
    s.Range("C4:C5").NumberFormat = "$0.0000"
    s.Columns("B:C").AutoFit
End Sub

Public Sub OptimizeSends()
    ' Requires the Excel Solver add-in. The two emails compete for one shared audience.
    Dim s As Worksheet
    If HasTab("Allocation") Then Exit Sub
    Set s = ThisWorkbook.Worksheets.Add
    s.Name = "Allocation"
    s.Range("B2").Value = "Optimal email mix under a shared budget"
    s.Range("B4").Value = "Men"
    s.Range("B5").Value = "Women"
    s.Range("C4:C5").Value = 0
    s.Range("D4").Formula = "=Campaigns!I12*Campaigns!E7-Campaigns!E8"
    s.Range("D5").Formula = "=Campaigns!I13*Campaigns!E7-Campaigns!E8"
    s.Range("B7").Value = "Projected net gain"
    s.Range("C7").Formula = "=SUMPRODUCT(C4:C5,D4:D5)"
    s.Range("B8").Value = "Total cost"
    s.Range("C8").Formula = "=SUM(C4:C5)*Campaigns!E8"
    s.Range("D8").Formula = "=Campaigns!C8"
    s.Range("B9").Value = "Total sends"
    s.Range("C9").Formula = "=SUM(C4:C5)"
    s.Range("D9").Formula = "=Campaigns!C17"
    s.Columns("B:D").AutoFit
    s.Activate
    Application.Run "Solver.xlam!SolverReset"
    Application.Run "Solver.xlam!SolverOk", "$C$7", 1, 0, "$C$4:$C$5", 2
    Application.Run "Solver.xlam!SolverAdd", "$C$8:$C$9", 1, "$D$8:$D$9"
    Application.Run "Solver.xlam!SolverAdd", "$C$4:$C$5", 3, "0"
    Application.Run "Solver.xlam!SolverAdd", "$C$4:$C$5", 4
    Application.Run "Solver.xlam!SolverSolve", False
End Sub
