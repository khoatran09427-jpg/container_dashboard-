% Gửi dữ liệu giả lập từ MATLAB lên Web Dashboard
url = 'http://127.0.0.1:5000/api/readings';
options = weboptions('MediaType', 'application/json', ...
                     'HeaderFields', {'X-API-Key', 'khoa2026xyz'}, ...
                     'Timeout', 10);
for k = 1:1000                         % gửi 1000 lần, mỗi lần cách 3 giây
    data = struct('tag', 'TAG-A001', ...
                  'temp', 5 + 5*rand, ...     % 5 đến 10 độ C
                  'hum', 55 + 10*rand, ...    % 55 đến 65 %
                  'door_open', rand < 0.1);   % khoảng 10% lần cửa mở
    try
        webwrite(url, data, options);
        fprintf('Lần %d: nhiệt độ %.1f, độ ẩm %.1f\n', k, data.temp, data.hum);
    catch err
        fprintf('Không gửi được: %s\n', err.message);
    end
    pause(3);
end