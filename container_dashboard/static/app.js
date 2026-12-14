function cell(row, text) {
  const td = row.insertCell();
  td.textContent = text;
  return td;
}

function badge(row, text, bad) {
  const span = document.createElement("span");
  span.className = bad ? "badge bad" : "badge";
  span.textContent = text;
  row.insertCell().appendChild(span);
}

function addAlert(list, text, ok) {
  const li = document.createElement("li");
  li.textContent = text;
  if (ok) li.className = "ok";
  list.appendChild(li);
}

const time = (t) => new Date(t * 1000).toLocaleTimeString("vi-VN");

async function getJSON(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(res.status);
  return res.json();
}

async function refresh() {
  const status = document.getElementById("status");
  try {
    const data = await getJSON("/api/containers");
    const past = await getJSON("/api/alerts");
    const rows = document.getElementById("rows");
    const alerts = document.getElementById("alerts");
    rows.replaceChildren();
    alerts.replaceChildren();

    for (const c of data.containers) {
      const tr = rows.insertRow();
      cell(tr, c.id);
      cell(tr, c.tag);
      cell(tr, c.temp === null ? "--" : c.temp.toFixed(1) + " °C");
      cell(tr, c.hum === null ? "--" : c.hum.toFixed(1) + " %");
      if (c.door_open === null) cell(tr, "--");
      else badge(tr, c.door_open ? "Mở" : "Đóng", c.door_open);
      if (!c.online) badge(tr, "Mất tín hiệu", true);
      else badge(tr, c.alerts.length ? "Bất thường" : "Bình thường", c.alerts.length > 0);
      for (const a of c.alerts) addAlert(alerts, `${c.id}: ${a}`);
    }
    for (const c of data.containers) {
      if (!c.online) addAlert(alerts, `${c.id}: Mất tín hiệu`);
    }
    if (!alerts.children.length) addAlert(alerts, "Không có cảnh báo", true);

    const history = document.getElementById("history");
    history.replaceChildren();
    for (const a of past.alerts) {
      const tr = history.insertRow();
      cell(tr, a.name);
      cell(tr, a.message);
      cell(tr, time(a.started));
      cell(tr, a.ended ? time(a.ended) : "Đang diễn ra");
    }

    document.getElementById("total").textContent = data.containers.length;
    document.getElementById("alerting").textContent = data.containers.filter(c => c.alerts.length).length;
    document.getElementById("doors").textContent = data.containers.filter(c => c.door_open).length;
    status.textContent = "Cập nhật lúc " + time(Date.now() / 1000);
  } catch (e) {
    status.textContent = "Mất kết nối tới máy chủ";
  }
  setTimeout(refresh, 3000);
}

refresh();
