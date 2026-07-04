const percent = 98;
let dashboardData = [];
const circle = document.querySelector(".progress-circle");
const radius = 85;
const circumference = 2 * Math.PI * radius;
circle.style.strokeDasharray = circumference;
const offset = circumference - (percent / 100) * circumference;
setTimeout(() => {circle.style.strokeDashoffset = offset;}, 500);
const ctx = document.getElementById("performanceChart");


new Chart(ctx,{
    type:"line",
    data:{
        labels:["08:00","10:00","12:00","14:00","16:00","18:00"],
        datasets:[
            {
                label:"Actual",
                data:[10,28,52,82,95,88],
                borderColor:"#00ff88",
                backgroundColor:"rgba(0,255,136,.15)",
                borderWidth:3,
                tension:.4,
                fill:true
            },
            {
                label:"Expected",
                data:[15,35,60,85,100,95],
                borderColor:"#ff9800",
                borderWidth:3,
                tension:.4
            }
        ]
    },


    options:{
        responsive:true,
        maintainAspectRatio:false,
        plugins:{
            legend:{
                labels:{
                    color:"white"
                }
            }
        },
        scales:{
            x:{
                ticks:{
                    color:"#bfefff"
                },
                grid:{
                    color:"rgba(255,255,255,.05)"
                }
            },
            y:{
                ticks:{
                    color:"#bfefff"
                },
                grid:{
                    color:"rgba(255,255,255,.05)"
                }
            }
        }
    }
});


const recoveryCtx = document.getElementById("recoveryChart");
new Chart(recoveryCtx,{
    type:"line",
    data:{
        labels:["Mon","Tue","Wed","Thu","Fri","Sat","Sun"],
        datasets:[{
            label:"Recovery",
            data:[72,76,81,88,92,96,99],
            borderColor:"#00ffff",
            backgroundColor:"rgba(0,229,255,.15)",
            fill:true,
            tension:.4,
            borderWidth:3,
            pointRadius:5,
            pointBackgroundColor:"#00ffff"
        }]
    },
    options:{
        responsive:true,
        maintainAspectRatio:false,
        plugins:{
            legend:{
                labels:{
                    color:"white"
                }
            }
        },
        scales:{
            x:{
                ticks:{
                    color:"#bdefff"
                },
                grid:{
                    color:"rgba(255,255,255,.05)"
                }
            },
            y:{
                min:60,
                max:100,
                ticks:{
                    color:"#bdefff"
                },
                grid:{
                    color:"rgba(255,255,255,.05)"
                }
            }
        }
    }
});


const uploadBtn = document.getElementById("uploadBtn");
const uploadInput = document.getElementById("uploadInput");
uploadBtn.addEventListener("click", () => {uploadInput.click();});
uploadInput.addEventListener("change", handleExcel);
function handleExcel(event) {
    const file = event.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = function (e) {
        const data = new Uint8Array(e.target.result);
        const workbook = XLSX.read(data, {type: "array"});
        // ชื่อ Sheet แรก
        const sheetName = workbook.SheetNames[0];
        // อ่านข้อมูล
        const worksheet = workbook.Sheets[sheetName];
        // แปลงเป็น JSON
        const jsonData = XLSX.utils.sheet_to_json(worksheet);
        dashboardData = jsonData;
        updateDashboard(dashboardData);
        console.log(jsonData);
        alert("โหลดไฟล์สำเร็จ : " + file.name);

    };
    reader.readAsArrayBuffer(file);
}


function updateDashboard(data){console.log(data);}
function updateDashboard(data){
    const health = data[0].Health;document.getElementById("healthValue").innerHTML = health + "%";}

const energy = data.map(item=>item.Energy);
performanceChart.data.datasets[0].data = energy;
performanceChart.update();

const recovery = data.map(item=>item.Recovery);
recoveryChart.data.datasets[0].data = recovery;
recoveryChart.update();

const faultCount = data.filter(x=>x.Fault>0).length;
document.querySelector(".fault-summary h3").innerHTML=faultCount;

cells[i].classList.remove("normal");
cells[i].classList.add("fault");

cells[i].classList.remove("fault");
cells[i].classList.add("normal");

document.querySelector(".efficiency").innerHTML=
data[0].Efficiency+"%";

document.querySelector(".energy").innerHTML=
data[0].Energy+" kWh";

document.querySelector(".recovery-rate").innerHTML=
data[0].Recovery+"%";