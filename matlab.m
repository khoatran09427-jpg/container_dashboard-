clear; clc; close all;

% --- CẤU HÌNH ---
comPort  = "COM3";
baudRate = 115200;

webUrl   = "https://mauve-external-moonstone.ngrok-free.dev/api/readings";
apiKey   = "khoa2026xyz";

webOpts  = weboptions( ...
    'MediaType', 'application/json', ...
    'HeaderFields', { ...
    'ngrok-skip-browser-warning', 'true'; ...
    'X-API-Key', char(apiKey) ...
    }, ...
    'Timeout', 5 ...
    );

% --- KẾT NỐI SERIAL ---
s = serialport(comPort, baudRate);
configureTerminator(s, "LF");
flush(s);

% --- ĐỒ THỊ REAL-TIME ---
fig = figure('Name', 'Backscatter Sensor + Web Sync');
subplot(2,1,1);
hTemp = animatedline('Color', 'r', 'LineWidth', 1.5);
hHum  = animatedline('Color', 'b', 'LineWidth', 1.5);
legend('Nhiet do (C)', 'Do am (%)', 'Location', 'northwest');
ylabel('Gia tri'); grid on;

subplot(2,1,2);
hRssi = animatedline('Color', [0 0.6 0], 'LineWidth', 1.5);
ylim([-90 -10]);
xlabel('So goi tin'); ylabel('RSSI (dBm)'); grid on;

disp("Dang nghe du lieu tu ESP32 tren " + comPort + "... Dong cua so do thi de dung.");
pktCount = 0;

while ishandle(fig)
    if s.NumBytesAvailable > 0
        lineStr = strtrim(readline(s));

        if startsWith(lineStr, "DATA,")
            parts = split(lineStr, ",");
            if numel(parts) == 6
                tagId = str2double(parts(2));
                temp  = str2double(parts(3));
                hum   = str2double(parts(4));
                door  = str2double(parts(5));
                rssi  = str2double(parts(6));

                % Bỏ qua nếu bất kỳ giá trị nào bị NaN (tránh lỗi 400 Bad Request)
                if any(isnan([tagId, temp, hum, door, rssi]))
                    continue;
                end

                pktCount = pktCount + 1;
                tagStr = sprintf("TAG-A%03d", round(tagId));

                % 1. Vẽ đồ thị real-time
                addpoints(hTemp, pktCount, temp);
                addpoints(hHum,  pktCount, hum);
                addpoints(hRssi, pktCount, rssi);
                drawnow limitrate;

                % 2. Gửi JSON chuẩn lên Flask
                payload = struct( ...
                    'tag',       tagStr, ...
                    'temp',      temp, ...
                    'hum',       hum, ...
                    'door_open', logical(door == 1) ...
                    );

                try
                    webwrite(webUrl, payload, webOpts);
                    fprintf("Gui OK #%d | %s | Temp: %d C | Hum: %d %% | Cua: %d | RSSI: %d dBm\n", ...
                        pktCount, tagStr, temp, hum, door, rssi);
                catch ME
                    fprintf("Loi gui web: %s | JSON: %s\n", ME.message, jsonencode(payload));
                end
            end
        elseif startsWith(lineStr, "Dang nghe")
            disp(lineStr);
        end
    end
    pause(0.01);
end

clear s;
disp("Da ngat ket noi " + comPort);