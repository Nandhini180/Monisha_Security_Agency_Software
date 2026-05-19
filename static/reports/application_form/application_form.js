(function () {
  const downloadButton = document.getElementById("download-application-pdf");
  const sheet = document.querySelector(".sheet");

  if (!downloadButton || !sheet) {
    return;
  }

  const waitForImages = async () => {
    const images = Array.from(sheet.querySelectorAll("img"));
    await Promise.all(
      images.map((image) => {
        if (image.complete && image.naturalWidth > 0) {
          return Promise.resolve();
        }
        return new Promise((resolve) => {
          image.addEventListener("load", resolve, { once: true });
          image.addEventListener("error", resolve, { once: true });
        });
      })
    );
  };

  downloadButton.addEventListener("click", async (event) => {
    event.preventDefault();

    if (typeof html2pdf === "undefined") {
      window.location.href = downloadButton.href;
      return;
    }

    const filename = downloadButton.dataset.filename || "application-form.pdf";
    const previousText = downloadButton.textContent;
    downloadButton.textContent = "Generating...";
    downloadButton.setAttribute("aria-busy", "true");
    sheet.classList.add("exporting");

    try {
      await waitForImages();
      await document.fonts.ready;

      await html2pdf()
        .set({
          margin: 0,
          filename,
          image: { type: "jpeg", quality: 1 },
          html2canvas: {
            scale: 4,
            useCORS: true,
            allowTaint: true,
            backgroundColor: "#ffffff",
            scrollX: 0,
            scrollY: 0,
            windowWidth: 816,
            windowHeight: 1056,
          },
          jsPDF: {
            unit: "px",
            format: [816, 1056],
            orientation: "portrait",
            compress: true,
          },
          pagebreak: { mode: ["avoid-all"] },
        })
        .from(sheet)
        .save();
    } finally {
      sheet.classList.remove("exporting");
      downloadButton.textContent = previousText;
      downloadButton.removeAttribute("aria-busy");
    }
  });
})();
