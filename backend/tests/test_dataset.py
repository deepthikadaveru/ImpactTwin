from impacttwin.services.dataset import quality
def test_planned_data_is_not_measured():
 q=quality([{'scenario':{},'data_origin':'planned_scenario','baseline':None,'observed':None,'observed_delta':None}]);assert q['valid_records']==0 and q['measured_records']==0
def test_missing_schema_reported():
 assert quality([{'data_origin':'measured_lab'}])['issues']
